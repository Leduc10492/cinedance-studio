#!/usr/bin/env python3
"""g40.py — the scene engine: the script writes the Seedance prompt.

The agent fills a short spec from the screenplay: the blocking on the place's plan (start, moves, turns) and, per beat,
the action, the lines and an acting task. This script computes the line of action, the eligible set-ups, who each
set-up sees, the screen order and thirds, presence and end positions (blocking.py), the acting cues and the head
texts (acting.py), picks the angle, size, view, height and camera move, writes the prompt in Chinese (default) or
English with the head (TASK, REFERENCES, WHO PLAYS WHAT, LINES, WHERE EVERYONE IS, SHOT LIST, FORMAT), and lints
it (lint40.py), fixing what it can. Exit 0 when a prompt is written; 2 when the spec or bible cannot be read or breaks
the schema; 3 when lint errors block the build (<id>.blocked.prompt.txt names the fields to change).

    python3 -I g40.py build  spec.json [--lang en] [--out DIR] [--fresh] [--have FILE]   # Chinese by default; --lang en
    python3 -I g40.py show   spec.json                      # the shot table only
    python3 -I g40.py reroll spec.json --shot 4[,6]          # a new choice for those shots
    python3 -I g40.py freeze spec.json --shot 2,5            # pin the resolved choices into force
    python3 -I g40.py deliver spec.json                      # copy the latest bundle to <id>.final.*
    python3 -I g40.py verify-echo <id> echo.txt [--out DIR]       # or out/<id>.payload.json
    python3 -I g40.py schema                                 # the input schema of the spec and the bible
    python3 -I g40.py film build FOLDER [--part P03] [--lang en]
    python3 -I g40.py film check FOLDER

The one strict rule: no subject is ever centred. Every other rule is a default or a fix.
Standard library only. Data: scripts/lib40.json (+ lib_blocking.json, lib_acting.json, lib_lint.json).
"""
import argparse
import difflib
import hashlib
import json
import math
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = None
# the one version of the engine; the report header, every message, settings.json, resolved.json and the
# four libraries' meta carry it (tests/test_402_C.py checks that they agree)
ENGINE_VERSION = '2.4.3'
# the blocking, acting and lint modules live next to this script; `python3 -I` leaves the script's folder
# off sys.path, so it is added here (standard library only)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
# the helper modules' bytecode is cached in the user's cache folder, never in the skill folder
try:
    _pc = os.path.join(os.path.expanduser('~'), 'Library', 'Caches', 'scene_prompt_writer') if sys.platform == 'darwin' else \
        os.path.join(os.environ.get('XDG_CACHE_HOME') or os.path.join(os.path.expanduser('~'), '.cache'), 'scene_prompt_writer')
    os.makedirs(_pc, exist_ok=True)
    sys.pycache_prefix = _pc
    sys.dont_write_bytecode = False
except Exception:
    pass
import asset_registry as AR  # noqa: E402
import blocking as BK  # noqa: E402
import acting as AC  # noqa: E402
import lint40 as LN  # noqa: E402
import zhgrammar as ZG  # noqa: E402
import writer as WR  # noqa: E402
import acting_pass as AP  # noqa: E402  (CineDance 1.2.1: the acting goes through cinedance-acting's builder)


class _R6Off(object):
    """The v2 module while both of its switches are off: nothing of it runs and it is not even imported, so a
    default build is byte for byte (and nearly to the millisecond) the integ engine's."""
    @staticmethod
    def speech():
        return False

    @staticmethod
    def camera():
        return False

    @staticmethod
    def line_readings(x):
        return None

    @staticmethod
    def set_switch(kind, value):
        return None


R6 = _R6Off


def r6_load():
    """Load the v2 module (SCENE_SPEECH=v2 / SCENE_CAMERA=v2, or the CLI flags --speech v2 / --camera v2)."""
    global R6
    if R6 is _R6Off:
        import r6 as _r6
        _r6.bind(sys.modules[__name__])
        R6 = _r6
    return R6


def r6_default(kind):
    """the release default of a v2 switch. The environment wins; else `engine_defaults.json` next to this script
    (shipped skills carry {"speech": "v2", "camera": "v2"}); else off (the repository and its tests)."""
    env = (os.environ.get('SCENE_' + kind.upper()) or os.environ.get('GK_' + kind.upper()) or '').strip().lower()
    if env:
        return env
    try:
        with open(os.path.join(HERE, 'engine_defaults.json'), encoding='utf-8') as f:
            return str(json.load(f).get(kind) or '').strip().lower()
    except (OSError, ValueError):
        return ''


# ---------------------------------------------------------------- intent first (local patch 2.4.3+if1)
# `rewrite`: "advise" keeps the writer's own words and choices where the engine used to rewrite or override them, and
# reports each one as ADVICE (the words the engine would have written); "fix" is the engine as shipped. The spec's
# `rewrite` wins, then env SCENE_REWRITE, then `rewrite` in engine_defaults.json, else "fix".
ADVISE_CODES = frozenset(('F-LENS-FACE', 'F-THING', 'F-STILL', 'F-LIGHT', 'F-LIGHT-DAY-BLACK', 'F-CENTRE', 'F-HELD',
                          'F-NEG', 'F-SHINE', 'F-LITERAL', 'F-SCAR', 'F-SIMILE', 'F-EYES', 'F-GLOW', 'F-DAMAGE',
                          'F-EYELIGHT'))
NEG_ADVISE = frozenset(('F-NEG', 'F-EYELIGHT', 'F-SIMILE'))


def rewrite_mode(spec=None):
    v = (spec or {}).get('rewrite') if isinstance(spec, dict) else None
    if isinstance(v, str) and v.strip().lower() in ('advise', 'fix'):
        return v.strip().lower()
    d = r6_default('rewrite')
    return d if d in ('advise', 'fix') else 'fix'


def advising(sc, code=None):
    adv = getattr(sc, 'advise', None) or ()
    return bool(adv) and (code is None or code in adv)


def advice_add(sc, where, code, before, after):
    lst = getattr(sc, 'advice', None)
    if lst is None:
        return
    row = (where, code, before, after)
    if row not in lst and not (after and any(r[2] == before and r[3] == after for r in lst)):
        lst.append(row)


if 'v2' in (r6_default('speech'), r6_default('camera')):
    r6_load()
WR.bind(sys.modules[__name__])


def writer_mode(spec=None):
    """2.0: 'v2' (the five-part prompt, the default) or 'classic' (the block layout of 1.x): the spec's
    `_writer` (the --writer flag), else SCENE_WRITER, else `writer` in engine_defaults.json."""
    v = (spec or {}).get('_writer') or r6_default('writer') or 'v2'
    return v if v in ('v2', 'classic') else 'v2'


def geometry_on(sc):
    """2.3.0: the frame geometry (who is in each frame, the face's third from the set-up's picture, the line across
    cuts, set-up variety): the --geometry flag (`_geometry`), else the spec's `geometry`, else SCENE_GEOMETRY, else
    `geometry` in engine_defaults.json, else on. Off prints the cast lines, the thirds and the set-ups of 2.2.0."""
    spec = getattr(sc, 'spec', None) or {}
    v = spec.get('_geometry')
    if v is None and isinstance(spec.get('geometry'), bool):
        v = 'on' if spec['geometry'] else 'off'
    v = str(v if v is not None else (r6_default('geometry') or 'on')).strip().lower()
    return v not in ('off', 'false', '0', 'no')


def frame_words_mode(spec):
    """2.4.0: 'full' (the 2.3.2 frame words: the face's third and the other side, the stops, postures and turns at their
    seconds, the hit mechanics in every hit shot, the sun ahead in the classic LIGHT line) or 'plain' (the default: none
    of these words printed; the plan keeps the geometry and the spots). The --frame-words flag (`_frame_words`), else
    the spec's `frame_words`, else SCENE_FRAME_WORDS, else `frame_words` in engine_defaults.json, else plain."""
    spec = spec or {}
    v = spec.get('_frame_words')
    if v is None:
        v = spec.get('frame_words')
    v = str(v if v is not None else (r6_default('frame_words') or 'plain')).strip().lower()
    return 'full' if v == 'full' else 'plain'


def insert_move_mode(spec):
    """2.4.1: where the handheld drift of an insert (a detail of hands or a thing), a top-down detail or a point of view
    goes: 'hands' (the default: down to the hands and the thing they work, never to a face) or 'face' (2.4.0 / 2.3.2:
    a held reaction or a poetic "drifts in on the face", also on an insert). The --insert-move flag (`_insert_move`),
    else the spec's `insert_move`, else SCENE_INSERT_MOVE, else `insert_move` in engine_defaults.json, else hands.
    2.4.2: 'hands' also turns an unmoved shot of hands at work to the hands (shot_hand_act); 'inserts' is the 2.4.1
    rule (inserts only), byte for byte."""
    spec = spec or {}
    v = spec.get('_insert_move')
    if v is None:
        v = spec.get('insert_move')
    v = str(v if v is not None else (r6_default('insert_move') or 'hands')).strip().lower()
    return v if v in ('face', 'inserts') else 'hands'


def close_word_mode(spec):
    """2.4.3: the Chinese word of the size `close` on a face: 'jinjing' (近景, the default, = 2.4.2) or 'texie' (特写;
    the tight size then reads 大特写 also in the shot list). Measured on renders (22.11): 近景 drew a face about 0.42 of
    the frame height in quiet scenes but 0.10–0.18 in a fight; the fight skill (1.6.2) writes `close_word` texie into
    its spec. The --close-word flag (`_close_word`), else the spec's `close_word`, else SCENE_CLOSE_WORD, else
    `close_word` in engine_defaults.json, else jinjing. English is never changed."""
    spec = spec or {}
    v = spec.get('_close_word')
    if v is None:
        v = spec.get('close_word')
    v = str(v if v is not None else (r6_default('close_word') or 'jinjing')).strip().lower()
    return 'texie' if v == 'texie' else 'jinjing'


def blow_swing_mode(spec):
    """2.4.3: when the handheld view swings with a blow: 'after' (the default: 0.2 s after the contact, worded "after
    the blow lands", so the frame of the contact stays sharp; judges saw the peak blow smeared) or 'at' (2.4.2: at the
    contact second). The --blow-swing flag (`_blow_swing`), else the spec's `blow_swing`, else SCENE_BLOW_SWING, else
    `blow_swing` in engine_defaults.json, else after."""
    spec = spec or {}
    v = spec.get('_blow_swing')
    if v is None:
        v = spec.get('blow_swing')
    v = str(v if v is not None else (r6_default('blow_swing') or 'after')).strip().lower()
    return 'at' if v == 'at' else 'after'


BLOW_SWING_AFTER = 0.2      # 2.4.3: the swing starts this long after the contact


def fight_shots_mode(spec):
    """2.4.2: 'live' (the default) or '2.4.1'. Live: in a fight clip (spec `fight`, register or genre action) a hit,
    confront or chase shot keeps the key event 1.0 s before its cut (the peak 1.5 s) and its look before the blow
    (`by`) 0.3 s after its cut; a hit shot at chest, close or tight frames the face the blow lands on; a spectacle shot
    (a fall, a crash, a splash, no task) asks no task (F-TASK). '2.4.1' gives the 2.4.1 prompt and report byte for byte
    (an explicit `force.on` still frames its person). The --fight-shots flag (`_fight_shots`), else the spec's
    `fight_shots`, else SCENE_FIGHT_SHOTS, else `fight_shots` in engine_defaults.json, else live."""
    spec = spec or {}
    v = spec.get('_fight_shots')
    if v is None:
        v = spec.get('fight_shots')
    v = str(v if v is not None else (r6_default('fight_shots') or 'live')).strip().lower()
    return '2.4.1' if v == '2.4.1' else 'live'


FIGHT_SHOT_TYPES = ('hit', 'confront', 'chase')


def fight_clip(spec):
    """2.4.2: the clip is a fight or an action clip (spec `fight`, register or genre action) and fight_shots is live."""
    if not isinstance(spec, dict) or fight_shots_mode(spec) != 'live':
        return False
    return bool(spec.get('fight')) or spec.get('register') == 'action' or spec.get('genre') == 'action'


def fight_shot(sc, b):
    """2.4.2: a shot of a fight clip whose beat is a blow, a grab, a confront or a chase (fight_clip)."""
    if not fight_clip(getattr(sc, 'spec', None)):
        return False
    return getattr(b, 'type', None) in FIGHT_SHOT_TYPES or bool({'hit', 'grab'} & set(getattr(b, 'needs', None) or ()))


def cut_head(b, t, C):
    """2.4.2: how far after its cut the instant t of beat b sits at least: a density part's own margin, else a fight
    shot's look before the blow (`_lead`) 0.3 s (`lead_head`), else event_head (1.0 s)."""
    if b.get('_head_s') is not None:
        return b.get('_head_s')
    if t is not None and any(abs(t - x) < 1e-6 for x in (b.get('_lead') or ())):
        return C.get('lead_head', 0.3)
    return C['event_head']


def cut_akeys(b):
    """2.4.2: the key-like acting seconds of beat b for the cut margins: its akeys but a fight shot's look before the blow
    (`_lead`; the peak's `by` is a key act elsewhere)."""
    ld = b.get('_lead') or ()
    return [x for x in (b.akeys or []) if not any(abs(x - y) < 1e-6 for y in ld)]


def cut_key_tail(b, C):
    """2.4.2: how far before its cut the key event of beat b sits at least: a density part's own margin, else in a fight
    shot (`_fight`) 1.0 s (`key_tail_fight`), the peak 1.5 s, else key_tail (1.5 s)."""
    if b.get('_tail_k') is not None:
        return b.get('_tail_k')
    if b.get('_fight') and not b.get('peak'):
        return C.get('key_tail_fight', 1.0)
    return C['key_tail']


def insert_class(b):
    """2.4.1: 'insert' for a shot framed as a detail (the angle's class insert, size insert, or a top-down detail),
    'pov' / 'mirror' for those angles, else None. The writer frames a person's detail as their hands at work."""
    L = lib()
    A = dict(L['angles'], **L['angles_forced']).get(getattr(b, 'angle', None)) or {}
    cls = A.get('class')
    if cls in ('pov', 'mirror'):
        return cls
    if cls == 'insert' or getattr(b, 'size', None) == 'insert' or getattr(b, 'angle', None) == 'top_down':
        return 'insert'
    return None


def opener_default():
    """2.0: no service opener unless the spec asks for one (`opener: true`); engine_defaults.json `opener`."""
    return r6_default('opener') in ('true', '1', 'yes', 'on')
import lib_overlay as LO  # noqa: E402


def lib():
    global _LIB
    if _LIB is None:
        with open(os.path.join(HERE, 'lib40.json'), encoding='utf-8') as f:
            _LIB = json.load(f)
        LO.apply(_LIB, 'lib40')      # the words overlay (lib_w402.json)
        _compile(_LIB)
    return _LIB


RX = {}


def _compile(L):
    inf = L['infer']
    for k in ('hit', 'run', 'walk', 'handover', 'approach', 'turn', 'lift', 'crowd', 'time_en', 'time_zh'):
        RX[k] = re.compile(inf[k], re.I)
    for code, f in L['fixes'].items():
        if code in ('F-DRAW', 'F-POS'):
            continue        # compiled on first use (LazyRow), only the rows whose words stand in a text
        for lang in ('en', 'zh'):
            if isinstance(f.get(lang), list):
                RX[(code, lang)] = [(re.compile(p, re.I if lang == 'en' else 0), r) for p, r in f[lang]]
    RX['audit_en'] = re.compile(L['fixes']['F-CENTRE']['audit_en'], re.I)
    RX['neg_audit'] = re.compile(L['fixes']['F-NEG']['generic_en'], re.I)
    RX['audit_zh'] = re.compile(L['fixes']['F-CENTRE']['audit_zh'])
    RX['cue_en'] = re.compile(L['fixes']['F-CUE']['en'], re.I)
    RX['cue_zh'] = re.compile(L['fixes']['F-CUE']['zh'])
    RX['zh_bracket'] = RX[('F-BRACKET', 'zh')]
    RX['han'] = re.compile(r'[一-鿿]')
    RX['cyr'] = re.compile('[\u0400-\u04FF]')
    RX['kana'] = re.compile(r'[぀-ヿ]')
    RX['hangul'] = re.compile(r'[가-힯]')
    RX['ph'] = re.compile(r'\{(\w+)\}')
    RX['cam_en'] = re.compile(r'(?<!CAMERA )\b(?:camera|tripod|cameram[ae]n)\b', re.I)
    RX['cam_zh'] = re.compile(r'摄影机|摄像机|机位|摄影师')
    RX['dialogue'] = re.compile(r'\{[^{}\n]*\}')
    RX['quoted'] = re.compile(r'“[^”\n]*”|"[^"\n]*"|\{[^{}\n]*\}|「[^」\n]*」|『[^』\n]*』')
    RX['zh_keep'] = re.compile(r'(“[^”\n]*”|"[^"\n]*"|\{[^{}\n]*\}|「[^」\n]*」|『[^』\n]*』|@[A-Za-z0-9_]+)')
    RX['tag'] = re.compile(r'@[A-Za-z0-9_]+')
    # 3.5.1
    words = sorted(L.get('zh_swap_words') or {}, key=len, reverse=True)
    RX['zh_words'] = re.compile('|'.join(re.escape(w) for w in words)) if words else None
    # a reduplicated sound word (AA, AABB, ABAB) is never swapped
    sc_ = '[' + re.escape(L['zh_sound']['chars']) + ']'
    RX['zh_sound_rep'] = re.compile(r'((%s)(%s)\2\3|(%s)\4(%s)\5|(%s)\6)' % (sc_, sc_, sc_, sc_, sc_))
    V = L['v351']
    RX['putaway_en'] = re.compile(V['face']['putaway_en'], re.I)
    RX['putaway_zh'] = re.compile(V['face']['putaway_zh'])
    RX['move_en'] = re.compile(V['face']['final_move_en'], re.I)
    RX['move_zh'] = re.compile(V['face']['final_move_zh'])
    RX['grip_hand_en'] = re.compile(V['insert']['held_en'], re.I)
    RX['grip_hand_zh'] = re.compile(V['insert']['held_zh'])
    RX['surface_en'] = re.compile(V['insert']['surface_en'], re.I)
    RX['surface_zh'] = re.compile(V['insert']['surface_zh'])
    RX['child'] = re.compile(V['insert']['child_rx'], re.I)
    RX['pad'] = re.compile(V['pad']['rx'], re.I)
    for p in ('tap', 'light', 'full'):
        RX['power_' + p] = re.compile(V['pad']['power_rx'][p], re.I)
    RX['ss_frame'] = re.compile(V['single_shot']['frame'], re.I)
    RX['ss_multi'] = re.compile(V['single_shot']['multi'], re.I)
    RX['ss_heading'] = re.compile(V['single_shot']['heading'])
    # 3.5.3
    W = L['v353']
    for k, src in (('look', W['seen']), ('shared', W['seen']), ('hands', W['seen']), ('prep', W['peak']), ('then', W['peak']),
                   ('thin', W['scale']), ('head', W['anatomy']), ('leg', W['anatomy']), ('arm', W['anatomy']),
                   ('side', W['anatomy']), ('gaze', W['cues']), ('phone', W['cues']), ('blow', W['grab']), ('grab', W['grab']),
                   ('struggle', W['grab'])):
        RX[k + '_en'] = re.compile(src[k + '_en'], re.I)
        RX[k + '_zh'] = re.compile(src[k + '_zh'])
    RX['inert_name'] = re.compile(W['inert']['name_rx'], re.I)
    RX['inert_en'] = re.compile(W['inert']['text_en'], re.I)
    RX['inert_zh'] = re.compile(W['inert']['text_zh'])
    RX['live_en'] = re.compile(W['inert']['live_en'], re.I)
    RX['live_zh'] = re.compile(W['inert']['live_zh'])
    RX['speech_en'] = re.compile(W['speech']['en'], re.I)
    RX['speech_zh'] = re.compile(W['speech']['zh'])
    RX['ext'] = re.compile(W['sky']['exterior_rx'], re.I)
    RX['ground_en'] = re.compile(W['seen']['ground_en'], re.I)
    RX['ground_zh'] = re.compile(W['seen']['ground_zh'])
    # the instants of a beat: "at 9.5s", "(2.4 s)", "第9秒", "9.5秒时"; never a range ("1.6–3.2秒") or a duration ("约1.5秒")
    RX['ev_range'] = re.compile(r'(\d+(?:\.\d+)?)\s*[–—-]\s*(\d+(?:\.\d+)?)\s*(?:秒|s\b)')
    RX['ev_zh'] = re.compile(r'(?<![\d.约每这前后近])(?<!约 )(?<!大约)(\d+(?:\.\d+)?)\s*秒(?!钟|里|内|之内|左右|长|的时间|多)')
    RX['ev_en'] = re.compile(r'(?:\b(?:at|from|by|until|till)\s+|\(\s*|(?:^|(?<=[.;:!?]))\s*)(\d+(?:\.\d+)?)\s*s\b(?!\s*(?:long|later|of)\b)', re.I)


# ---------------------------------------------------------------- small helpers

def other_lang(lang):
    return 'en' if lang == 'zh' else 'zh'


def default_lang():
    """Chinese by default; English on request (--lang en or the spec's `lang`). The environment (SCENE_LANG) or
    `"lang"` in engine_defaults.json next to this script changes the default."""
    env = (os.environ.get('SCENE_LANG') or '').strip().lower()
    if env in ('en', 'zh'):
        return env
    if r6_default('lang') in ('en', 'zh'):
        return r6_default('lang')
    return lib()['meta'].get('default_lang', 'en')


def T(x, lang):
    """The text of x in lang: a plain string, or {en, zh}; a missing language falls back to the other one."""
    if isinstance(x, dict):
        return x.get(lang) or x.get(other_lang(lang)) or x.get('en') or ''
    return x if isinstance(x, str) else ('' if x is None else str(x))


def canon(x):
    """The one reading of a free-text field that the solver uses in both languages: the English text when there is one, else the Chinese."""
    if isinstance(x, dict):
        return x.get('en') or x.get('zh') or ''
    return x if isinstance(x, str) else ('' if x is None else str(x))


def fill(tpl, **kw):
    """One pass over {name} placeholders; values are never re-scanned; a value that ends with the Chinese words the
    template puts right after it is not said twice."""
    tpl = BK.undouble(tpl, kw)
    return RX['ph'].sub(lambda m: str(kw[m.group(1)]) if m.group(1) in kw else m.group(0), tpl)


def L2(key_path, lang, **kw):
    node = lib()
    for k in key_path.split('.'):
        node = node[k]
    return fill(T(node, lang), **kw)


def h8(*parts):
    return hashlib.md5('|'.join(str(p) for p in parts).encode('utf-8')).hexdigest()[:12]


def tiny(*parts):
    return int(hashlib.md5('|'.join(str(p) for p in parts).encode('utf-8')).hexdigest()[:6], 16) / float(0xFFFFFF) * 0.5


def side_word(side, lang):
    return T(lib()['words']['side'][side], lang)


def opp(side):
    return 'right' if side == 'left' else 'left'


# a centred, symmetrical frame is allowed only where the user asks for it explicitly; without the ask the off-centre
# rule holds everywhere
CENTRE_WORDS = ('centre', 'center')
# the angle classes that put a soft mass on one side of the frame; a shot centred on request takes none of them
# unless its own `force.angle` names one
CENTRE_SKIP = ('shoulder', 'through', 'depth', 'mirror', 'pov')


def spec_centre(sc):
    """the spec's top-level `force: {"third": "centre"}`: every shot of the clip is centred (the service opener
    excepted), and a pass brief keeps its centre words."""
    f = sc.spec.get('force') if isinstance(sc.spec.get('force'), dict) else {}
    v = f.get('third')
    return isinstance(v, str) and v.strip().lower() in CENTRE_WORDS


def centre_asked(sc, b):
    """True when this shot is centred on the user's request: the beat's `force.third` is "centre" (or "center"),
    or the beat names no third and the spec's top-level `force.third` is "centre". Never the service opener."""
    if b.get('opener') or b.angle == 'opener':
        return False
    ft = (b.force or {}).get('third')
    if isinstance(ft, str) and ft.strip().lower() in CENTRE_WORDS:
        return True
    return not ft and spec_centre(sc)


def centre_words(key, lang, **kw):
    """the centred-on-request wordings (lib40 fixes.F-CENTRE.asked)."""
    return L2('fixes.F-CENTRE.asked.' + key, lang, **kw)


def centre_pin(sc, pk, V):
    """the placement of a shot centred on request, by the placement form of the shot (pin, two, wide, insert and
    their tall-frame forms)."""
    P = lib()['fixes']['F-CENTRE']['asked']['placements']
    key = {'v_close': 'v_pin', 'v_mass': 'v_pin'}.get(pk, pk)
    if key not in P:
        key = 'v_pin' if sc.vertical else 'pin'
    return centre_words('placements.' + key, sc.lang, **V)


def shot_list_words(ns, lang):
    """shot numbers as words: "3", "3 and 5", "2–4 and 6" (EN); "3", "3、5", "2–4、6" (ZH)."""
    runs = []
    for n in sorted(set(ns)):
        if runs and n == runs[-1][1] + 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    parts = []
    for a, e in runs:
        parts += ['%d–%d' % (a, e)] if e >= a + 2 else [str(x) for x in range(a, e + 1)]
    if lang == 'zh':
        return '、'.join(parts)
    return parts[0] if len(parts) == 1 else ', '.join(parts[:-1]) + ' and ' + parts[-1]


def offcentre_lock(sc, beats, base):
    """the off-centre lock, naming the shots centred on the user's request (the base line when there are none)."""
    cs = [b.i + 1 for b in beats if b.get('centre')]
    if not cs:
        return base
    lang = sc.lang
    if len(cs) == len(beats):
        return centre_words('lock_all', lang)
    many = len(cs) > 1
    return centre_words('lock_some', lang, shots=shot_list_words(cs, lang),
                        Shots='Shots' if many else 'Shot', are='are' if many else 'is')


def fmt_t(x):
    """A time as a whole number when it is one, else one decimal."""
    return str(int(round(x))) if abs(x - round(x)) < 1e-6 else ('%.1f' % x)


def clean_sentence(s):
    s = re.sub(r',(\s*,)+', ',', s)
    s = re.sub(r'\s+([,;.:])', r'\1', s)
    s = re.sub(r'([,;])\s*([,;])', r'\2', s)
    s = re.sub(r'\s{2,}', ' ', s)
    s = re.sub(r'(on the (?:left|right) third)(?:,? on the (?:left|right) third)+', r'\1', s)
    return s.strip()


def det_free(noun, lang='en'):
    """A noun that follows a possessive: no leading article or possessive of its own."""
    if lang != 'en' or not noun:
        return noun
    return re.sub(r'^\s*(?:the|a|an|his|her|their|its|my|your|our)\s+', '', noun, flags=re.I)


def poss(label, noun, lang='en'):
    """"@grandpa 's skirts of his long coat", never "'s the"; Chinese: label + 的 + noun."""
    if lang == 'zh':
        return '%s的%s' % (label, noun)
    return "%s 's %s" % (label, det_free(noun, lang))


_POSS_CLASH = re.compile(r"(@[A-Za-z0-9_]+ 's|\b(?!(?:it|he|she|that|there|what|who|here|let|where|how|one|everyone|someone|nobody)'s\b)[A-Za-z]+'s)"
                         r" (?:the|a|an|his|her|their|its) (?=\w)", re.I)


def grammar_en(text):
    """the article clashes a template or a fix can leave, outside the quoted lines: "@x 's the skirts" ->
    "@x 's skirts", "the a thin line" / "his a split" -> "a thin line" / "a split"."""
    parts = RX['quoted'].split(text) if RX.get('quoted') else [text]
    quoted = RX['quoted'].findall(text) if RX.get('quoted') else []
    out = []
    for i, seg in enumerate(parts):
        seg = _POSS_CLASH.sub(lambda m: m.group(1) + ' ', seg)
        seg = re.sub(r'\b(?:the|a|an|his|their|its)\s+((?:a|an|the)\s)', r'\1', seg)
        # one of a unit is singular: "about 1 steps" -> "about 1 step", "1 metres" -> "1 metre"
        seg = re.sub(r'(?<![\d.,])\b1 (metre|meter|step|pace|second|foot|yard|centimetre|hand)s\b', r'1 \1', seg)
        seg = re.sub(r'(?<![\d.,])\b1 (inch)es\b', r'1 \1', seg)
        out.append(seg)
        if i < len(quoted):
            out.append(quoted[i])
    return ''.join(out)


def _stem(w):
    if len(w) > 4 and w.endswith('ies'):
        return w[:-3] + 'y'
    if len(w) > 4 and w.endswith(('ches', 'shes', 'xes', 'sses')):
        return w[:-2]
    if len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
        return w[:-1]
    return w


def fg_words(x):
    """The content words of a place text (English reading), stemmed, for the foreground check."""
    stop = lib()['v351']['fg']['stop_en']
    out = set()
    for w in re.findall(r"[a-z]+", canon(x).lower()):
        if len(w) >= 4 and w not in stop:
            out.add(_stem(w))
    return out


def position_part(text):
    """Where the camera stands in a set-up text: the words before it starts looking somewhere."""
    return re.split(r",?\s+(?:looking|toward|towards|facing|across|along|over|onto|into|down|up)\b", text or '', 1)[0]


_NUMW = {'twenty': 20, 'thirty': 30, 'forty': 40, 'fifty': 50, 'sixty': 60, 'seventy': 70, 'eighty': 80, 'ninety': 90,
         'hundred': 100}


def place_span(text):
    """The largest distance a place map names in metres (digits or a round number word)."""
    best = 0.0
    t = (text or '').lower()
    for m in re.finditer(r'(\d+(?:[.,]\d+)?)\s*(?:-\s*)?(?:m\b|metres?|meters?|米)', t):
        try:
            best = max(best, float(m.group(1).replace(',', '.')))
        except ValueError:
            pass
    for m in re.finditer(r'\b(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred)[- ](?:\w+[- ])?(?:metres?|meters?)', t):
        best = max(best, float(_NUMW[m.group(1)]))
    return best


class Obj(dict):
    __getattr__ = dict.get

    def __setattr__(self, k, v):
        self[k] = v


# ---------------------------------------------------------------- the scene context

class Scene(object):
    def __init__(self, spec, base, lang=None, out=None, prev=None, carry=None, fresh=False):
        L = lib()
        self.spec = spec
        self.base = base
        self.lang_explicit = bool(lang or spec.get('lang'))
        self.lang = lang or spec.get('lang') or default_lang()
        if self.lang not in ('en', 'zh'):
            self.lang = default_lang()
        self.lang_notes = []     # (where, the other language's text used) for a field missing the build language
        self.zh_missing = []     # (field, the English printed) where no Chinese name or default exists
        # the seed and every choice read the spec's own id; the files carry the language suffix
        self.id = str(spec.get('id') or 'scene')
        self.file_id = str(spec.get('_file_id') or self.id)
        self.out = out
        self.text = ''
        self.film = bool(spec.get('_film'))
        self.film_card_used = set(spec.get('_film_card_used') or [])
        self.fixes = []          # (where, code, before, after)
        self.tips = []
        self.asks = []           # (question, assumption)
        self.checks = []         # (where, code, what the writer fixes before delivering), printed as CHECK lines
        self.prev_res = prev     # latest resolved.json of this id (sticky choices)
        self.carry = carry       # end_state of the part this one continues
        self.fresh = fresh
        self.keep = set(spec.get('keep') or [])
        self.rewrite = rewrite_mode(spec)
        # the codes whose rewrite of the writer's words becomes ADVICE (a code the spec's own `keep` names stays silent)
        self.advise = (ADVISE_CODES - self.keep) if self.rewrite == 'advise' else frozenset()
        self.advice = []         # (where, code, the words as written, what the engine would have written)
        self._probing = False
        self.keep |= self.advise
        self.seed = spec.get('seed', 1)
        self.aspect = spec.get('aspect') or '21:9'
        self.vertical = self.aspect == '9:16'
        self.res = spec.get('resolution') or '1080p'
        self.numbers = bool(spec.get('numbers'))
        self.binding = spec.get('binding') or 'tags'
        self.bible = self._load_bible()
        self._people()
        self._place()
        self._things()
        self._foreground()
        self.regime = spec.get('regime') or 'handheld'
        if self.regime not in ('handheld', 'smooth', 'static') or spec.get('camera_style') == 'poetic_handheld':
            self.regime = 'handheld'        # 2.3.0: the poetic handheld camera is handheld in every shot

    # -- loading
    def _load_bible(self):
        b = self.spec.get('bible')
        # the schema's notes (a text where a list is expected, read as a list of one) are NOTES of the build
        own = self.spec.get('_schema_notes')
        unk_spec, unk_bible = [], []
        self.unread = []     # 2.3.2: the acting-skill fields read by nothing (ERROR A-UNREAD in build_one), never F-SCHEMA
        bref = b if isinstance(b, dict) else None
        if isinstance(b, str) and any(str(x).startswith('bible.') for x, _ in own or []):
            bref = load_bible_checked(b if os.path.isabs(b) else os.path.join(self.base, b))[0]
        for path, what in own or []:
            if what.startswith(UNKNOWN_FIELD):
                if acting_unread(self.spec, path, bref):
                    self.unread.append(path)
                    continue
                (unk_bible if path.startswith('bible') else unk_spec).append(path + what[len(UNKNOWN_FIELD):])
                continue
            self.fixes.append((path, 'F-SCHEMA', 'the input as written', what))
        # an unknown field of the spec is a CHECK (a typo loses its words); of the bible, a NOTE (a bible
        # carries notes of its own); one line each, every path listed
        if unk_spec:
            self.checks.append(('spec', 'F-SCHEMA', '%d unknown field%s, read by nothing: %s' % (
                len(unk_spec), '' if len(unk_spec) == 1 else 's', '; '.join(unk_spec))))
        if unk_bible:
            self.fixes.append(('bible', 'F-SCHEMA', '%d unknown field%s' % (len(unk_bible), '' if len(unk_bible) == 1 else 's'),
                               'read by nothing: ' + '; '.join(unk_bible)))
        if isinstance(b, dict):
            return b
        if isinstance(b, str):
            p = b if os.path.isabs(b) else os.path.join(self.base, b)
            bb, notes, errs = load_bible_checked(p)
            if isinstance(bb, dict):
                if own is None:
                    self.unread += [path for path, what in notes if what.startswith(UNKNOWN_FIELD) and acting_unread(self.spec, path, bb)]
                    unk = [path + what[len(UNKNOWN_FIELD):] for path, what in notes if what.startswith(UNKNOWN_FIELD)
                           and path not in self.unread]
                    for path, what in notes:
                        if not what.startswith(UNKNOWN_FIELD):
                            self.fixes.append((path, 'F-SCHEMA', 'the input as written', what))
                    if unk:
                        self.fixes.append(('bible', 'F-SCHEMA', '%d unknown field%s' % (len(unk), '' if len(unk) == 1 else 's'),
                                           'read by nothing: ' + '; '.join(unk)))
                return bb
            self.tips.append('the bible %s could not be read (%s); built from the spec alone.' % (b, '; '.join(errs)[:200]))
        return {}

    def _people(self):
        bp = self.bible.get('people') or {}
        sp = self.spec.get('people') or {}
        self.people = {}
        for k, v in list(bp.items()) + list(sp.items()):
            self.people.setdefault(k, {}).update(v if isinstance(v, dict) else {})
        cast = [c for c in (self.spec.get('cast') or []) if isinstance(c, str)]
        extras = [c for c in (self.spec.get('extras') or []) if isinstance(c, str)]
        self.cast, self.extras = cast, extras
        self.far = []
        for f in self.spec.get('far') or []:
            if isinstance(f, dict) and f.get('who'):
                self.far.append(f)
        for t in cast + extras + [f['who'] for f in self.far]:
            self.people.setdefault(t, {})
        # the state of
        # this clip replaces the person's anatomy, behaviour and the other body lines it gives; a dead, unconscious,
        # sleeping or powered-off person is inert
        W = lib()['v353']
        self.inert = set()
        for t, st in (self.spec.get('state') or {}).items():
            P = self.people.get(t)
            if not isinstance(P, dict) or not isinstance(st, str):
                continue
            S = (P.get('states') or {}).get(st)
            P = dict(P)
            if isinstance(S, dict):
                for k in W['anatomy']['state_keys']:
                    if k in S:
                        P[k] = S[k]
                if 'anatomy' in S and 'anatomy_far' not in S:
                    P.pop('anatomy_far', None)   # the state's anatomy replaces the far line too (now in every shot)
                P['_state_anatomy'] = 'anatomy' in S
            P['_state'] = st
            P['_state_text'] = S.get('text') if isinstance(S, dict) else None
            self.people[t] = P
            txt = canon(P.get('_state_text')) + ' ' + T(P.get('_state_text'), 'zh')
            if P.get('inert') is None and (RX['inert_name'].search(st.strip()) or RX['inert_en'].search(txt) or RX['inert_zh'].search(txt)):
                P['inert'] = True
        for t, P in self.people.items():
            if isinstance(P, dict) and P.get('inert') is True:
                self.inert.add(t)
        # the scar and damage table on the person's own picture words (ref, costume, anatomy)
        for t in dict.fromkeys(cast + extras + [f['who'] for f in self.far]):
            if isinstance(self.people.get(t), dict):
                self.people[t] = risk_person(self, t, self.people[t])
        # a scene with no people builds from the place and its things, with no QUESTION and no @someone
        # a scene with only far figures is a scene with no people near the camera, plus its far lines
        self.nobody = not cast and not extras
        # screen order: the sides string wins, else the cast order
        order = list(cast)
        sides = self.spec.get('sides')
        if isinstance(sides, str):
            m = re.match(r'\s*(@\w+)\s+left of\s+(@\w+)', sides)
            if m and m.group(1) in order and m.group(2) in order:
                a, b = m.group(1), m.group(2)
                order.remove(a)
                order.insert(order.index(b), a)
        self.order = order + [e for e in extras if e not in order]
        self.pos = {t: i for i, t in enumerate(self.order)}

    def _place(self):
        p = self.spec.get('place')
        places = self.bible.get('places') or {}
        self.place_key = None
        if isinstance(p, dict):
            self.place = p
        elif isinstance(p, str) and p in places:
            self.place, self.place_key = places[p], p
        else:
            self.place = {}
            if p:
                self.place = {'name': p}
        # a card per hour and per state: the spec's hour or place_state picks it
        self.card_note = None
        want = self.spec.get('place_state') or self.spec.get('hour')
        cards = self.place.get('cards') if isinstance(self.place.get('cards'), dict) else {}
        if want and want in cards and isinstance(cards[want], dict):
            alt = dict(self.place)
            alt.update({k: v for k, v in cards[want].items() if k != 'card'})
            alt['card'] = cards[want].get('card') or self.place.get('card')
            alt['hour'] = cards[want].get('hour') or (want if want in ('day', 'dusk', 'night', 'neon', 'dawn') else self.place.get('hour'))
            self.card_note = '%s card for "%s"' % (alt['card'], want)
            self.place = alt
        pl = self.place
        # a kerosene or oil lamp is its own source (oil_lamp and its aliases)
        if isinstance(pl.get('light'), dict) and isinstance(pl['light'].get('key'), dict):
            kt = pl['light']['key'].get('type')
            srcs = lib()['light_gen']['sources']
            if isinstance(kt, str) and kt not in srcs:
                for name, st in srcs.items():
                    if kt.lower() in (st.get('aliases') or []):
                        pl = dict(pl)
                        pl['light'] = dict(pl['light'])
                        pl['light']['key'] = dict(pl['light']['key'], type=name)
                        self.place = pl
                        break
        self.newlight = isinstance(pl.get('light'), dict) and isinstance(pl['light'].get('key'), dict) \
            and pl['light']['key'].get('type') in lib()['light_gen']['sources']
        su = pl.get('setups') or {}
        if not su:
            su = {'A': {'en': 'the near side of the place', 'zh': '场景近处', 'facing': 0},
                  'B': {'en': 'the far side of the place, looking back', 'zh': '场景远处，回头看', 'facing': 180}}
        self.setups = su
        self.setup_keys = list(su.keys())

    def _things(self):
        self.things = dict(self.bible.get('things') or {})
        self.things.update(self.spec.get('things') or {})
        self.props = dict(self.spec.get('props') or {})

    def _foreground(self):
        """the near foreground of a set-up is a thing of the action's own spot. In an open place (a
        stage, open: true, or a map that spans 30 m or more) a near thing that names the camera's own spot or one of
        the card's far landmarks is background only; the set-up takes a near thing of the stage instead."""
        V = lib()['v351']['fg']
        pl = self.place
        self.stage = pl.get('stage')
        op = pl.get('open')
        if op is None:
            op = bool(self.stage) or place_span(canon(pl.get('map'))) >= V['open_metres']
        self.open_place = bool(op)
        stage_w = fg_words(self.stage) if self.stage else set()
        lm_w = [fg_words(x) for x in (pl.get('landmarks') or [])]
        self.setup_near, self.fg_far, self.fg_notes = {}, {}, []
        pool = [x for x in (pl.get('stage_near') or []) if canon(x)]
        for k, s in self.setups.items():
            nears = [x for x in (s.get('near') or []) if canon(x)] if isinstance(s, dict) else []
            pos = fg_words(position_part(canon(s) if isinstance(s, dict) else ''))
            keep, far = [], []
            for n in nears:
                nw = fg_words(n)
                on_stage = bool(nw & stage_w)
                away = (self.open_place and (bool(nw & pos) or any(nw & lw for lw in lm_w))) or bool(s.get('far'))
                (far if (away and not on_stage) else keep).append(n)
            self.setup_near[k] = keep
            self.fg_far[k] = far
            for n in keep:
                if canon(n) not in [canon(p) for p in pool]:
                    pool.append(n)
        for idx, k in enumerate(self.setup_keys):
            if self.fg_far.get(k) and not self.setup_near.get(k):
                own = [canon(x) for x in self.fg_far[k]]
                cand = [p for p in pool if canon(p) not in own]
                if cand:
                    self.setup_near[k] = [cand[idx % len(cand)]]
                self.fg_notes.append((k, self.fg_far[k], self.setup_near.get(k) or []))
                self.fixes.append(('set-up %s near' % k, 'F-FG',
                                   '; '.join(canon(x) for x in self.fg_far[k]) + ' (the camera\'s own spot or a far landmark)',
                                   ('; '.join(canon(x) for x in self.setup_near.get(k) or []) or 'no near layer') +
                                   ' (the action\'s own spot); the far thing stays background'))

    def T(self, x, where=None):
        """A field in the build language; a field written only in the other language is used as it is, with a NOTE."""
        if isinstance(x, dict):
            v = x.get(self.lang)
            if v:
                return v
            o = x.get(other_lang(self.lang))
            if o:
                if o not in [t for _, t in self.lang_notes]:
                    self.lang_notes.append((where or 'text', o))
                return o
            return ''
        return T(x, self.lang)

    def is_animal(self, tag):
        return isinstance(tag, str) and self.P(tag).get('kind') == 'animal'

    def animal_class(self, tag):
        P = self.P(tag)
        c = P.get('anatomy_class') or P.get('class')
        if c in ('hoofed', 'pawed'):
            return c
        blob = ' '.join(canon(P.get(k)) for k in ('species', 'name', 'tag', 'design', 'ref')).lower()
        A = lib()['v351']['animal']
        if re.search(A['hoofed_rx'], blob):
            return 'hoofed'
        if re.search(A['pawed_rx'], blob):
            return 'pawed'
        return 'pawed'

    def one_armed(self, tag):
        return self.arm_side(tag) is not None

    def floats(self, tag):
        """a being that floats (`floats: true`, or float/hover/fly in its anatomy) never stands on the ground."""
        if not isinstance(tag, str) or self.is_animal(tag):
            return False
        P = self.P(tag)
        if P.get('floats') is not None:
            return bool(P.get('floats'))
        an = canon(P.get('anatomy')) + ' ' + T(P.get('anatomy'), 'zh')
        return bool(re.search(lib()['v40_auto']['physics']['float_rx'], an, re.I))

    def arm_side(self, tag):
        """the one remaining hand of a one-armed person ('left'/'right'), else None. `one_arm` names it; a bare
        3.5.6 `hand` counts only with an anatomy clause that names the missing limb (the schema refuses it otherwise);
        `handed` is the dominant hand of a two-handed person and never makes anyone one-armed."""
        if not isinstance(tag, str):
            return None
        P = self.P(tag)
        if P.get('one_arm') in ('left', 'right'):
            return P['one_arm']
        if P.get('hand') in ('left', 'right') and ONE_ARM_RX.search(canon(P.get('anatomy')) + ' ' + T(P.get('anatomy'), 'zh')):
            return P['hand']
        return None

    # -- people helpers
    def P(self, tag):
        return self.people.get(tag) or {}

    def name(self, tag):
        return T(self.P(tag).get('name'), self.lang) or tag.lstrip('@').replace('_', ' ').capitalize()

    def pron(self, tag, kind):
        pr = self.P(tag).get('pronoun') or 'they'
        w = lib()['words']['pron'].get(pr, lib()['words']['pron']['they'])
        if self.lang == 'zh':
            return w['zh']
        return w[kind]

    def label(self, tag):
        """How a person or thing is written inside the prompt body."""
        if not tag:
            return ''
        if tag in self.things:
            return T(self.things[tag].get('tag') or self.things[tag].get('name') or tag, self.lang)
        p = self.P(tag)
        if not tag.startswith('@'):
            # a group, animal or stranger with a bare key is written by the sheet REFERENCES binds
            # (@line, @cow), else by its bible tag words, never by the raw key (the_line, the_concierge)
            if isinstance(p.get('sheet'), str) and p['sheet'].startswith('@'):
                return p['sheet']
            return T(p.get('tag') or p.get('name') or tag.replace('_', ' '), self.lang)
        if self.spec.get('quick') is True and p.get('sheet'):
            return p['sheet']
        if words_stranger(self, tag):
            # 2.2.0: a stranger drawn by words only is written by their words, never by an @tag with no picture
            return T(p.get('name') or p.get('tag'), self.lang) or tag.lstrip('@').replace('_', ' ')
        return tag

    def hand(self, tag):
        h = self.arm_side(tag)
        if h in ('left', 'right'):
            return T(lib()['words']['hand_side'][h], self.lang)
        return T(lib()['words']['hand'], self.lang)

    def is_person(self, tag):
        return isinstance(tag, str) and tag in self.people


# ---------------------------------------------------------------- text fixes (positive rewrites)

def frame_subject(before):
    """F-STILL: the clause that ends where a still word starts has the frame as its subject (a frame word in it and no
    person after that word)."""
    cl = re.split(r'[,，;；]', before)[-1]
    m = None
    for m in re.finditer(r'(?<![\w-])(?:frame|camera|view|lens)(?![\w-])|画面|镜头', cl, re.I):
        pass
    return bool(m) and '@' not in cl[m.end():] and not re.search(r'\b(?:he|she|they|his|her|their)\b', cl[m.end():], re.I)


def fix_text(sc, text, where, ctx, codes=None):
    """intent first: with `rewrite: advise` the codes of ADVISE_CODES are tried on a copy (the probe), each rewrite
    is recorded as ADVICE, and the text goes on as written; every other code runs as before."""
    if not text:
        return text
    adv = getattr(sc, 'advise', None)
    if adv and not getattr(sc, '_probing', False):
        probe = tuple(c for c in (codes or _FIX_CODES) if c in adv)
        if probe:
            keep0 = sc.keep
            marks = [(lst, len(lst)) for lst in (sc.fixes, sc.checks, sc.asks) if isinstance(lst, list)]
            sc._probing, sc.keep = True, set(keep0) - set(adv)
            try:
                _fix_text(sc, text, where, ctx, probe)
                new = list(sc.fixes[marks[0][1]:])
            except Exception:
                new = []
            finally:
                for lst, k in marks:
                    del lst[k:]
                sc._probing, sc.keep = False, keep0
            for w_, code_, a_, b_ in new:
                if code_ in adv and a_ != b_:
                    a_, b_ = advice_words(text, a_, b_)
                    advice_add(sc, w_, code_, a_, b_)
    return _fix_text(sc, text, where, ctx, codes)


def advice_words(text, a, b):
    """if1c: an advice on a long line names the words that would change. The probe chains its rewrites, so the whole-line
    "before" of the second advice already held the first one's rewrite, words the user never wrote."""
    if not (isinstance(a, str) and isinstance(b, str)) or len(a) < 16 or '\n' in a:
        return a, b
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    j = 0
    while j < min(len(a), len(b)) - i and a[-1 - j] == b[-1 - j]:
        j += 1
    stops = '，。；：、,.;:！？!?（）() '
    while i > 0 and a[i - 1] not in stops:
        i -= 1
    while j > 0 and a[len(a) - j] not in stops:
        j -= 1
    fa, fb = a[i:len(a) - j].strip(), b[i:len(b) - j].strip()
    if not fa or fa not in text:
        return a, b
    return fa, (fb or '(removed)')


_FIX_CODES = ('F-LENS-FACE', 'F-THING', 'F-STILL', 'F-LIGHT', 'F-LIGHT-DAY-BLACK', 'F-CENTRE', 'F-HELD', 'F-NEG', 'F-SHINE',
              'F-LITERAL', 'F-SCAR', 'F-SIMILE', 'F-EYES', 'F-GLOW', 'F-DAMAGE', 'F-BRACKET', 'F-CUE')


def _fix_text(sc, text, where, ctx, codes=None):
    """Apply the free-text fixes to the agent's own words (never to spoken lines). Each rewrite is
    held as a token until the end, so no fix rewrites another fix's words."""
    if not text:
        return text
    lang = 'zh' if RX['han'].search(text) else 'en'
    L = lib()
    codes = codes or ('F-LENS-FACE', 'F-THING', 'F-STILL', 'F-LIGHT', 'F-LIGHT-DAY-BLACK', 'F-CENTRE', 'F-HELD', 'F-NEG', 'F-SHINE',
                      'F-LITERAL', 'F-SCAR', 'F-SIMILE', 'F-EYES', 'F-GLOW', 'F-DAMAGE', 'F-BRACKET', 'F-CUE')
    third = side_word(ctx.get('third', 'left'), sc.lang)
    other = side_word(opp(ctx.get('third', 'left')), sc.lang)
    toward = ctx.get('toward') or ''
    store = []

    def tok(s):
        store.append(s)
        return '\x02%d\x03' % (len(store) - 1)

    def show(s):
        return re.sub('\x02(\\d+)\x03', lambda m: store[int(m.group(1))], s)
    # a cue pinned to a quoted word is timed first (F-CUE); then every quoted span ("...", “...”, {...},
    # 「...」) is held as a token, so no fix touches a spoken or quoted line, in GOAL as everywhere else
    if 'F-CUE' in codes and 'F-CUE' not in sc.keep:
        def cue(m):
            t = ctx.get('word_time', lambda w: None)(m.group(1))
            if t is None:
                return tok(T(L['words']['during_line'], lang))
            return tok(('at %ss' % fmt_t(t)) if lang == 'en' else ('%s秒时' % fmt_t(t)))    # 5秒时, never 在5秒
        new = RX['cue_' + lang].sub(cue, text)
        if new != text:
            sc.fixes.append((where, 'F-CUE', show(text), show(new)))
            text = new
    text = RX['quoted'].sub(lambda m: tok(m.group(0)), text)
    for code in codes:
        if code in sc.keep and code != 'F-CENTRE':
            continue
        if code == 'F-LENS-FACE' and ctx.get('frontal_ok'):
            continue
        if code == 'F-CENTRE' and ctx.get('centre'):
            continue        # a frame centred on the user's request keeps the words that ask for it
        if code == 'F-CENTRE' and advising(sc, 'F-CENTRE') and not getattr(sc, '_probing', False):
            continue        # intent first: the writer's centre words stay (ADVICE names the third the engine would write)
        if code == 'F-LIGHT-DAY-BLACK' and sc.place.get('hour') not in (None, 'day'):
            continue
        if code == 'F-NEG':
            # a negated noun is drawn. 4.0: never a deletion; a table row rewrites the whole negated clause to
            # what is seen ("nobody speaks" -> "every mouth stays closed"); any other negation stays as written, as a CHECK
            N = L['fixes']['F-NEG']
            fl = re.I if lang == 'en' else 0
            new = text
            # the whole-clause rows of table_*_w first, then the old table
            for row in pick_rows(neg_rows(lang), new.lower()):
                new = row.rx.sub(lambda m, r_=row.rep: tok(m.expand(r_) if '\\' in r_ else r_), new)
            left = [m.group(0) for m in re.finditer(N['generic_' + lang], new, fl)]
            if lang == 'en':
                left += [m.group(0) for m in re.finditer(r'\b(?:nobody|no one|no-one)\b', new, re.I)]
            if new != text:
                sc.fixes.append((where, code, show(text), show(new)))
                text = new
            done = getattr(sc, '_neg_checked', set())
            for ph in dict.fromkeys(left):
                if ph.lower() not in done:
                    sc.checks.append((where, code, fill(T(N['check'], 'en'), phrase=ph)))
            continue
        if code == 'F-SCAR':
            # a scar as an old flat line in measures, its article and adjectives taken with it
            S = L['fixes']['F-SCAR']

            def scar(m, rep_):
                # a scar inside a negation ("no scar on the face", 脸上无疤) stays for F-NEG, which
                # writes the skin that is there; F-SCAR never draws the line the bible rules out
                if _negated_before(m.string, m.start()):
                    return m.group(0)
                g = m.groupdict()
                if lang == 'zh' and ZH_NEG_BEFORE.search(m.string[max(0, m.start() - 12):m.start()]):
                    return m.group(0)       # a negated scar (没有任何疤) stays as written; F-NEG checks it
                return tok(fill(rep_, n=zh_num(g.get('n')) or S['default_cm'], at=g.get('at') or ''))
            new = text
            for rx, rep_ in RX.get((code, lang), []):
                new = rx.sub(lambda m, r_=rep_: scar(m, r_), new)
            if new != text:
                sc.fixes.append((where, code, show(text), show(new)))
                text = new
            continue
        if code == 'F-CUE':
            continue          # done first, before the quotes are held
        if code == 'F-DAMAGE':
            # a noun-phrase row keeps the body part and its possessive ("his bruised
            # cheek" -> "his cheek with a ... bruise"), before the adjective rows
            new = text
            for rx, rep_ in RX.get((code, lang), []):
                if rx.groupindex:
                    new = rx.sub(lambda m, r_=rep_: tok(r_.replace('{det}', m.groupdict().get('det') or ('the' if lang == 'en' else ''))
                                                         .replace('{part}', m.groupdict().get('part') or '')
                                                         .replace('{verb}', m.groupdict().get('verb') or '').strip()), new)
            if new != text:
                sc.fixes.append((where, code, show(text), show(new)))
                text = new
        for rx, rep in RX.get((code, lang), []):
            if code == 'F-DAMAGE' and rx.groupindex:
                continue
            r = fill(rep, third=third if lang == sc.lang else ctx.get('third', 'left'),
                     other=other, toward=toward or (T(L['words']['edge_toward'], lang).replace('{other}', other)),
                     t=fmt_t(ctx.get('t', 0)))
            r = r.replace('\\1', '\x00')
            if code == 'F-STILL':
                # only where the frame itself is the subject: "she holds his gaze" and "@rui holds the notes, his eyes on
                # her in the rear-view mirror" stay acting
                parts = re.split(r'([;；])', text)
                for k, seg in enumerate(parts):
                    if re.search(r'(?<![\w-])(?:frame|camera|view|lens)(?![\w-])|画面|镜头', show(seg), re.I):
                        parts[k] = rx.sub(lambda m, seg=seg: tok(r.replace('\x00', m.group(1) if m.lastindex else ''))
                                          if (not r.strip() or frame_subject(show(seg[:m.start()]))) else m.group(0), seg)
                new = ''.join(parts)
            elif lang == 'en' and re.match(r'(?:a|an|the)\s', r):
                # a replacement that brings its own article takes the article and adjectives before the match
                # ("the fresh <scar>" -> "a thin pale line", never "the fresh a thin pale line")
                new = sub_consume(rx, text, lambda m: tok(r.replace('\x00', m.group(1) if m.lastindex else '')))
            else:
                new = rx.sub(lambda m: tok(r.replace('\x00', m.group(1) if m.lastindex else '')), text)
            if new != text:
                sc.fixes.append((where, code, show(text), show(new)))
                text = new
    if lang == 'en':
        text = grammar_en(clean_sentence(text))
    return show(text)


_NEG_BEFORE = re.compile(r"\b(?:no|not|never|without|free of|nor)\b(?:\s+(?:a|an|any|visible|old|single))*\s*$|(?:没有|没|无|不见|毫无)(?:任何)?(?:一道|一条)?\s*$", re.I)


def _negated_before(s, pos):
    """True when the words right before pos, inside their clause, are a negation ("no", "without a", 没有, 无)."""
    a = max(s.rfind(c, 0, pos) for c in ',;.:，；。：、\n')
    return bool(_NEG_BEFORE.search(s[a + 1:pos]))


_DET_BEFORE = re.compile(r'\b(?:the|a|an|his|her|their|its)\s+'
                         r'(?:(?!(?:the|a|an|his|her|their|its|and|or|but|with|to|of|in|on|at|from|by)\b)[a-z][a-z-]*\s+){0,2}$', re.I)


def sub_consume(rx, text, repl):
    """rx.sub with each match widened back over an article or possessive and up to two adjectives right before it, when the
    match itself does not open on an article."""
    out, pos = [], 0
    for m in rx.finditer(text):
        a = m.start()
        if not re.match(r'(?:the|a|an|his|her|their|its)\b', m.group(0), re.I):
            d = _DET_BEFORE.search(text, max(pos, a - 60), a)
            if d and d.end() == a:
                a = d.start()
        out.append(text[pos:a])
        out.append(repl(m))
        pos = m.end()
    out.append(text[pos:])
    return ''.join(out)


ZH_NEG_BEFORE = re.compile(r'(?:没有|没|无|不见|不带|看不出)[^，。；]*$')
_ZH_DIGITS = {'一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10, '半': 0.5}


def zh_num(x):
    """a length the writer wrote in Chinese numerals (两, 三, 十二, 半) as digits; digits stay."""
    if not x or re.match(r'^\d', str(x)):
        return x
    x = str(x)
    if x in _ZH_DIGITS:
        return fmt_t(_ZH_DIGITS[x])
    m = re.match(r'^([二三四五六七八九]?)十([一二三四五六七八九]?)$', x)
    if m:
        return str((_ZH_DIGITS.get(m.group(1), 1)) * 10 + _ZH_DIGITS.get(m.group(2), 0))
    return None


def risk_person(sc, tag, P):
    """F-SCAR and F-DAMAGE on a person's ref, costume, anatomy and costume texts, before any block prints
    them ("a fresh scar across the brow and a nose once broken" drew fresh wounds in 5 of 8 F2 takes)."""
    P = dict(P)

    def risk(x, where):
        if isinstance(x, dict):
            return {k: (fix_text(sc, v, '%s (%s)' % (where, k), {}, codes=('F-SCAR', 'F-DAMAGE')) if k in ('en', 'zh') and isinstance(v, str) else v)
                    for k, v in x.items()}
        return fix_text(sc, x, where, {}, codes=('F-SCAR', 'F-DAMAGE')) if isinstance(x, str) else x
    for k in ('ref', 'costume', 'anatomy', 'anatomy_far'):
        if P.get(k):
            P[k] = risk(P[k], 'bible %s %s' % (tag, k))
    if isinstance(P.get('costumes'), dict):
        P['costumes'] = {c: (dict(v, text=risk(v['text'], 'bible %s costume %s' % (tag, c))) if isinstance(v, dict) and v.get('text') else v)
                         for c, v in P['costumes'].items()}
    return P


# ---------------------------------------------------------------- 4.0.2: F-NEG on every field that reaches the prompt

_MOTIVE_KEYS = {'why', 'hides', 'want', 'wants', 'cause'}
_NEG_LEFT_EN = re.compile(r"\b(?:not|never|without|nothing|nobody|no one|none|neither|nor|cannot|instead of|rather than)\b|"
                          r"\b\w+n't\b|\bno\b(?!-)", re.I)
_NEG_LEFT_ZH = re.compile(r'而不是|毫无|没有|不要|不会|不|没|无|别|勿')
_NEG_LEX_ZH = re.compile(r'不锈钢|不慌不忙|不安|不禁|景别|别在|别着|别进|别好|别上|无名指|非常|特别|分别|区别|别的|别人|别处|告别|识别|'
                         r'辨别|淹没|埋没|出没|不断|不停|不时|不少|不同|不过|不仅|不管|差不多|不得不|并非|非得|是非|无数|无论|不论|'
                         r'不久|不远处|不远|不一会|好不容易|了不起|忍不住|止不住|禁不住|不由得|不自觉|不至于|不太|不大|毫不|别扭|'
                         r'别针|无线|无人机|无袖|无框|无领|非洲|不规则|不清|不易|不平')


def neg_rows(lang):
    """The F-NEG rows of a language, compiled once: the 4.0.2 table_*_w, then the 3.5/4.0 table."""
    k = ('neg_rows', lang)
    if k not in RX:
        N = lib()['fixes']['F-NEG']
        fl = re.I if lang == 'en' else 0
        rows = []
        for p, r in list(N.get('table_%s_w' % lang) or []) + list(N['table_' + lang]):
            rows.append(LazyRow(p, r, fl, _literal(p), 'F-NEG'))
        # the writer's eye-light words become the matte eye in every field ("no bright eyes, ever")
        for p, r in (lib()['fixes'].get('F-EYELIGHT') or {}).get(lang) or []:
            rows.append(LazyRow(p, r, fl, _literal(p), 'F-EYELIGHT'))
        RX[k] = rows
    return RX[k]


_NEG_ANY = re.compile(r"\b(?:not|no|never|without|nothing|nobody|none|neither|nor|cannot|instead|rather|unlit|shadowless|"
                      r"as if|as though|like an?|as \w+ as)\b|n't\b|[不没无别毫非勿]|好像|仿佛|像|宛如|如同|"
                      r"\beyes (?:glint|gleam|glisten|shin|glow|sparkl|blaz|burn|bright|wet|glassy)|light in (?:his|her|their)|"
                      r"catch ?lights?|(?:眼睛|眼神|目光|双眼|眸子)[^，。；]{0,3}[闪亮光火映]|\bsilen(?:t|ce)\b|寂静|沉默|声音|声息", re.I)


_NEG_CACHE = {}


def neg_rewrite(sc, text, where, motive=False, report=True):
    """F-NEG on one writer string, cached per process (the lint loop resolves the same spec again); the NOTE and the
    CHECK are recorded for each scene."""
    if not isinstance(text, str) or not text.strip():
        return text
    if motive:
        # a motive (want, wants, why, hides, a turn's cause, a listener's wants) is the writer's own words: never
        # rewritten; a negation left in it is one CHECK
        if report and ('F-NEG' not in sc.keep or advising(sc, 'F-NEG')):
            neg_motive_check(sc, text, where)
        return text
    adv = (getattr(sc, 'advise', None) or frozenset()) & NEG_ADVISE
    if adv:
        # intent first: the negation, eye-light and simile rows run on a copy; the words stay as written
        strict = frozenset(sc.keep) - adv
        akey = (text, 'advise', frozenset(k for k in strict if k in NEG_ADVISE))
        got = _NEG_CACHE.get(akey)
        if got is None:
            rec = _Rec(set(strict))
            out = _neg_rewrite(rec, text, '', motive, True)
            got = _NEG_CACHE[akey] = (out, rec.fixes, rec.checks)
        if report:
            for _, code, a, b in got[1]:
                if a != b:
                    advice_add(sc, where, code, a, b)
        return text
    key = (text, motive, frozenset(k for k in sc.keep if k in ('F-NEG', 'F-EYELIGHT', 'F-SIMILE')))
    got = _NEG_CACHE.get(key)
    if got is None:
        rec = _Rec(sc.keep)
        out = _neg_rewrite(rec, text, '', motive, True)
        got = _NEG_CACHE[key] = (out, rec.fixes, rec.checks, getattr(rec, '_neg_checked', set()))
    out, fx, ck, seen = got
    if report:
        for _, code, a, b in fx:
            sc.fixes.append((where, code, a, b))
        for _, code, msg in ck:
            sc.checks.append((where, code, msg))
        if seen:
            sc._neg_checked = getattr(sc, '_neg_checked', set()) | seen
    return out


def neg_motive_check(sc, text, where):
    """CHECK F-NEG for a negation in a motive field, which is printed as written."""
    probe = RX['quoted'].sub(' ', text)
    if RX['han'].search(probe):
        probe = re.sub(r'([\u4e00-\u9fff])[不没]\1', '\u3000', probe)     # an A-not-A question (会不会, 是不是) negates nothing
        lex = [(m.start(), m.end()) for m in _NEG_LEX_ZH.finditer(probe)]
        left = [m.group(0) for m in _NEG_LEFT_ZH.finditer(probe) if not any(a <= m.start() < b for a, b in lex)]
    else:
        left = [m.group(0) for m in _NEG_LEFT_EN.finditer(probe)]
    if not left:
        return
    clause = [c.strip() for c in re.split(r'[,;.，；。：:]', probe) if any(w in c for w in left)]
    ph = '; '.join(dict.fromkeys(clause)) or text
    sc.checks.append((where, 'F-NEG', fill(T(lib()['fixes']['F-NEG']['check_motive'], 'en'), phrase=ph[:160])))


class _Rec(object):
    """A scene stand-in that records what _neg_rewrite would report."""
    def __init__(self, keep):
        self.keep, self.fixes, self.checks = keep, [], []


def _neg_rewrite(sc, text, where, motive=False, report=True):
    """F-NEG on one writer string: the whole-clause rows (table_*_w, then the old table), and
    F-SIMILE; a row with an empty replacement drops a trailing clause that only names what the act avoids (F-NEG-DROP).
    Quoted words and {lines} are never touched. A negation left in a field the picture shows is one CHECK per field;
    a motive (why, hides, want) keeps its words and raises nothing (nothing in it is drawn)."""
    if not isinstance(text, str) or not text.strip():
        return text
    lang = 'zh' if RX['han'].search(text) else 'en'
    N = lib()['fixes']['F-NEG']
    store = []

    def tok(s):
        store.append(s)
        return '\x02%d\x03' % (len(store) - 1)

    def show(s):
        return re.sub('\x02(\\d+)\x03', lambda m: store[int(m.group(1))], s)
    held = RX['quoted'].sub(lambda m: tok(m.group(0)), text)
    if not _NEG_ANY.search(held):
        return text
    new = held
    dropped = False
    hit = set()
    low = held.lower()
    for row in pick_rows(neg_rows(lang), low):
        if row.code in sc.keep:
            continue
        rx, rep_ = row.rx, row.rep

        def one(m, rep_=rep_, code=row.code):
            nonlocal dropped
            hit.add(code)
            r = m.expand(rep_) if '\\' in rep_ else rep_
            if not r.strip(' ,，'):
                dropped = True
                return ''
            return tok(r)
        new = rx.sub(one, new)
    if 'F-SIMILE' not in sc.keep:
        for rx, rep in RX.get(('F-SIMILE', lang), []):
            n2 = rx.sub(lambda m, r_=rep: r_.replace('\\1', m.group(1) if m.lastindex else ''), new)
            if n2 != new:
                dropped = True
                new = n2
    if new != held:
        out = show(new)
        if lang == 'en':
            out = re.sub(r'\s+,', ',', out)
            out = re.sub(r',\s*,', ',', out)
            out = re.sub(r'^\s*,\s*', '', out)
            out = re.sub(r',\s*([.;:])', r'\1', out)
            out = re.sub(r'\s{2,}', ' ', out).strip()
        else:
            out = re.sub(r'^[，、；]+', '', out)
            out = re.sub(r'([，、；：（])[，、]+', r'\1', out)
            out = re.sub(r'，+', '，', out)
            out = re.sub(r'，([。；）])', r'\1', out).strip()
        if not out.strip(' ,.;，。；'):
            out = text          # a field the drop rows would empty keeps its words (and its CHECK)
        if out != text:
            if report:
                code = 'F-EYELIGHT' if hit == {'F-EYELIGHT'} else 'F-NEG'
                sc.fixes.append((where, 'F-NEG-DROP' if (dropped and len(out) < len(text)) or _only_cut(text, out) else code, text, out))
            text = out
    if report and not motive and 'F-NEG' not in sc.keep:
        probe = RX['quoted'].sub(' ', text)
        if lang == 'en':
            left = [m.group(0) for m in _NEG_LEFT_EN.finditer(probe)]
        else:
            lex = [(m.start(), m.end()) for m in _NEG_LEX_ZH.finditer(probe)]
            left = [m.group(0) for m in _NEG_LEFT_ZH.finditer(probe) if not any(a <= m.start() < b for a, b in lex)]
        if left:
            sc._neg_checked = getattr(sc, '_neg_checked', set())
            clause = [c.strip() for c in re.split(r'[,;.，；。：:]', probe) if any(w in c for w in left)]
            ph = '; '.join(dict.fromkeys(clause)) or text
            sc._neg_checked.add(ph.lower())
            sc.checks.append((where, 'F-NEG', fill(T(N['check'], 'en'), phrase=ph[:160])))
    return text


def _only_cut(before, after):
    """True when `after` keeps only words of `before`, in order (a clause taken out, nothing written in its place): the
    rewrite is recorded as F-NEG-DROP, a deletion by design (lint L07 reads the code)."""
    W = re.compile(r"[\w'’㐀-鿿]+")
    bw, aw = W.findall(before), W.findall(after)
    if RX['han'].search(before):
        bw, aw = list(''.join(bw)), list(''.join(aw))
    if len(aw) >= len(bw):
        return False
    rest = list(aw)
    for w in bw:
        if rest and rest[0] == w:
            rest.pop(0)
    return not rest


def neg_value(sc, v, where, motive=False):
    """neg_rewrite on a field that is a string or {en, zh} (other keys kept)."""
    if isinstance(v, str):
        return neg_rewrite(sc, v, where, motive)
    if isinstance(v, dict) and any(k in v for k in ('en', 'zh')):
        # the NOTE and the CHECK for the text the build prints (its language, else the other one it falls back to)
        shown = sc.lang if isinstance(v.get(sc.lang), str) and v.get(sc.lang) else other_lang(sc.lang)
        return {k: (neg_rewrite(sc, x, where, motive, report=(k == shown)) if k in ('en', 'zh') and isinstance(x, str) else x)
                for k, x in v.items()}
    return v


def positive_pass(sc):
    """F-NEG ran only on do, end and goal; every other field reached the prompt as written (by,
    why, leak, turn, listens, lands, how, wants, hides, moves.how, prop states, ref, costume, anchor, voice, sky, light,
    map, design). This pass rewrites them all, on copies, before anything reads them."""
    if 'F-NEG' in sc.keep and 'F-EYELIGHT' in sc.keep and not advising(sc):
        return
    sp = dict(sc.spec)
    beats = []
    for i, b in enumerate(sp.get('beats') or []):
        if not isinstance(b, dict):
            beats.append(b)
            continue
        b = dict(b)
        w = 'beats[%d]' % i
        for k in ('do', 'end', 'by', 'why', 'wants', 'lands', 'how', 'feel'):
            if b.get(k) is not None:
                b[k] = neg_value(sc, b[k], '%s.%s' % (w, k), k in _MOTIVE_KEYS)
        for k in ('turn', 'listens', 'leak'):
            v = b.get(k)
            if isinstance(v, dict) and not any(x in v for x in ('en', 'zh')):
                # {t, cause, by} / {who, wants, by} / {who, text}: each text inside
                d = dict(v)
                for kk in ('by', 'cause', 'wants', 'lands', 'text', 'do'):
                    if d.get(kk) is not None:
                        d[kk] = neg_value(sc, d[kk], '%s.%s.%s' % (w, k, kk), kk in _MOTIVE_KEYS)
                b[k] = d
            elif isinstance(v, (str, dict)):
                b[k] = neg_value(sc, v, '%s.%s' % (w, k))
        if isinstance(b.get('say'), list):
            items = []
            for j, it in enumerate(b['say']):
                if isinstance(it, dict) and it.get('how') is not None:
                    it = dict(it, how=neg_value(sc, it['how'], '%s.say[%d].how' % (w, j)))
                elif isinstance(it, list) and len(it) >= 3 and it[2] is not None:
                    it = list(it)
                    it[2] = neg_value(sc, it[2], '%s.say[%d][2]' % (w, j))
                items.append(it)
            b['say'] = items
        elif isinstance(b.get('say'), dict) and b['say'].get('how') is not None:
            b['say'] = dict(b['say'], how=neg_value(sc, b['say']['how'], '%s.say.how' % w))
        beats.append(b)
    if beats:
        sp['beats'] = beats
    for k in ('end', 'goal'):
        if sp.get(k) is not None:
            sp[k] = neg_value(sc, sp[k], k)
    for k in ('want', 'hides'):
        if isinstance(sp.get(k), dict):
            sp[k] = {t: neg_value(sc, v, '%s.%s' % (k, t), True) for t, v in sp[k].items()}
    if isinstance(sp.get('blocking'), dict) and isinstance(sp['blocking'].get('moves'), list):
        bl = dict(sp['blocking'])
        bl['moves'] = [dict(m, how=neg_value(sc, m['how'], 'blocking.moves[%d].how' % j)) if isinstance(m, dict) and m.get('how') else m
                       for j, m in enumerate(bl['moves'])]
        sp['blocking'] = bl
    if isinstance(sp.get('far'), list):
        sp['far'] = [dict(f, task=neg_value(sc, f['task'], 'far[%d].task' % j)) if isinstance(f, dict) and f.get('task') else f
                     for j, f in enumerate(sp['far'])]
        sc.far = [f for f in sp['far'] if isinstance(f, dict) and f.get('who')]     # Scene read them before this pass
    sc.spec = sp
    # the props of the clip (their states and resting places), the people, the place and its things
    props = {}
    for key, pv in sc.props.items():
        if isinstance(pv, dict):
            pv = dict(pv)
            if isinstance(pv.get('states'), list):
                st = []
                for j, row in enumerate(pv['states']):
                    if isinstance(row, list):
                        row = [neg_value(sc, x, 'props.%s.states[%d]' % (key, j)) if isinstance(x, (str, dict)) else x for x in row]
                    st.append(row)
                pv['states'] = st
            if pv.get('on') is not None:
                pv['on'] = neg_value(sc, pv['on'], 'props.%s.on' % key)
        props[key] = pv
    sc.props = props
    for t, P in list(sc.people.items()):
        if not isinstance(P, dict):
            continue
        P = dict(P)
        for k in ('ref', 'costume', 'anchor', 'voice', 'behaviour', 'design', 'staging'):
            if P.get(k) is not None:
                P[k] = neg_value(sc, P[k], 'people.%s.%s' % (t, k))
        if isinstance(P.get('costumes'), dict):
            P['costumes'] = {c: (dict(v, text=neg_value(sc, v['text'], 'people.%s.costumes.%s' % (t, c))) if isinstance(v, dict) and v.get('text') else v)
                             for c, v in P['costumes'].items()}
        sc.people[t] = P
    pl = dict(sc.place)
    for k in ('map', 'sky', 'sound', 'ground'):
        if pl.get(k) is not None:
            pl[k] = neg_value(sc, pl[k], 'place.%s' % k)
    if isinstance(pl.get('light'), dict) and isinstance(pl['light'].get('key'), dict):
        lt = dict(pl['light'])
        key = dict(lt['key'])
        if key.get('lands') is not None:
            key['lands'] = neg_value(sc, key['lands'], 'place.light.key.lands')
        lt['key'] = key
        pl['light'] = lt
    sc.place = pl
    used = set(sc.props) | {b.get('thing') for b in (sc.spec.get('beats') or []) if isinstance(b, dict) and isinstance(b.get('thing'), str)}
    for k, th in list(sc.things.items()):
        if isinstance(th, dict) and th.get('design') is not None:
            sc.things[k] = dict(th, design=neg_value(sc, th['design'], 'things.%s.design' % k))
            if k in used and 'F-NEG' not in sc.keep:
                design_absence(sc, th['design'], 'things.%s.design' % k)


def design_absence(sc, v, where):
    """CHECK F-NEG: a thing's design that names what is gone from it ("the labels peeled off", 标签撕掉了) draws the
    gone thing; never rewritten, never silent."""
    N = lib()['fixes']['F-NEG']
    txt = sc.T(v)
    if not txt:
        return
    rx = N['absence_zh'] if RX['han'].search(txt) else N['absence_en']
    m = re.search(rx, RX['quoted'].sub(' ', txt), 0 if RX['han'].search(txt) else re.I)
    if not m:
        return
    ph = [c.strip() for c in re.split(r'[,;.，；。：:]', txt) if m.group(0) in c] or [txt]
    sc.checks.append((where, 'F-NEG', fill(T(N['check_design'], 'en'), phrase=ph[0][:160])))


def zh_swap_parts(text, protect=()):
    """the rare-word swaps on whole words only, from the dictionary in lib_zh.json (13 kept forms,
    9 context forms; the 27 swaps that damaged words are gone, and no single character is swapped any more), never
    inside the quoted lines, the @tags, the protected texts (names, identity texts) or a sound word; a swap after which
    the ZH lint finds a new fault in its sentence is undone. Returns ([text], ['from→to', ...]); the reverted swaps are
    in zh_swap_parts.last_reverted."""
    new, changed, reverted = ZG.swap(text, protect=protect, sound=lib()['zh_sound']['chars'])
    zh_swap_parts.last_changed = changed
    zh_swap_parts.last_reverted = reverted
    return [new], ['%s→%s' % (c[0], c[1]) for c in changed]


zh_swap_parts.last_changed = []
zh_swap_parts.last_reverted = []


def zh_protect(sc):
    """The texts a swap never touches: every name and the identity texts of the bible (ref, anchor, costume,
    eyes, hair): the writer corrects those once in the bible, with a CHECK, never silently in the prompt."""
    got = getattr(sc, '_zh_protect', None)
    if got is not None:
        return got
    out = []
    for t, P in sc.people.items():
        if not isinstance(P, dict):
            continue
        for k in ('name', 'tag', 'ref', 'anchor', 'costume', 'eyes', 'hair', 'design'):
            v = P.get(k)
            z = v.get('zh') if isinstance(v, dict) else (v if isinstance(v, str) else None)
            if z and RX['han'].search(z):
                out.append(z)
    for th in sc.things.values():
        if isinstance(th, dict):
            for k in ('name', 'tag'):
                z = T(th.get(k), 'zh')
                if z and RX['han'].search(z):
                    out.append(z)
    sc._zh_protect = sorted(set(out), key=len, reverse=True)
    return sc._zh_protect


def zh_swapped(sc, f, t):
    """2.0.2: the engine's own word swaps (踉跄 -> 跌跌撞撞), kept so F-INTENT reads the writer's words through them."""
    got = getattr(sc, 'zh_swaps', None)
    if got is None:
        got = sc.zh_swaps = []
    if f and (f, t) not in got:
        got.append((f, t))


def fix_zh_chars(sc, text, where):
    if 'F-ZH-CHAR' in sc.keep or not text or not RX['han'].search(text):
        return text
    new = ''.join(zh_swap_parts(text, zh_protect(sc))[0])
    for f, t, a, b in zh_swap_parts.last_changed:
        sc.fixes.append((where, 'F-ZH-CHAR', a, b))
        zh_swapped(sc, f, t)
    for f, t, a, b, why in zh_swap_parts.last_reverted:
        sc.checks.append((where, 'F-ZH-CHAR', '%s→%s undone in "%s" (the ZH lint found %s after it); write the common word in '
                          'the field yourself' % (f, t, a[:60], why)))
    return new


def zh_chars_all(sc, blocks):
    """every field of a Chinese prompt, SOUND, CAST, PLACE and
    LOCKS included, gets the rare-word swaps; the
    spoken lines in {...}, the @tags, the names and the identity texts stay. A rare character with no common form is a
    CHECK; a rare sound character is a NOTE."""
    if 'F-ZH-CHAR' in sc.keep:
        return blocks
    L = lib()
    common = sc_common()
    out = []
    left = {}
    sounds = {}
    prot = zh_protect(sc)
    for k, txt in blocks:
        parts, changed = zh_swap_parts(txt, prot)
        new_txt = ''.join(parts)
        rare = sorted({ch for ch in RX['han'].findall(ZG.mask(new_txt)) if ch not in common and not _gb1(ch)})
        snd = [ch for ch in rare if ch in L['zh_sound']['chars']]
        if snd:
            # a rare sound character is a NOTE, never a swap
            sounds.setdefault(k, []).extend(snd)
            rare = [ch for ch in rare if ch not in snd]
        for f, t, a, b in zh_swap_parts.last_changed:
            sc.fixes.append((k, 'F-ZH-CHAR', a, b))        # every swap with its sentence, before and after
            zh_swapped(sc, f, t)
        for f, t, a, b, why in zh_swap_parts.last_reverted:
            sc.checks.append((k, 'F-ZH-CHAR', '%s→%s undone in "%s" (the ZH lint found %s after it); write the common word '
                              'in the field yourself' % (f, t, a[:60], why)))
        for ch in rare:
            left.setdefault(ch, []).append(k)
        out.append((k, new_txt))
    done_ = getattr(sc, '_zh_rare_done', set())
    left = {ch: ks for ch, ks in left.items() if ch not in done_}     # a later pass (the compact SHOT LIST) never repeats one
    if left:
        sc._zh_rare_done = done_ | set(left)
        where = sorted({k for ks in left.values() for k in ks}, key=lambda k: [x for x, _ in blocks].index(k))
        sc.checks.append(('prompt', 'F-ZH-CHAR', fill(L['v353']['checks']['rare'], chars=' '.join(sorted(left)), where=', '.join(where))))
    if sounds:
        sc.tips.append('the sound word characters %s (%s) stay as written: a sound is never swapped for another; write a common '
                       'sound word if the model misreads one.' % (' '.join(sorted({c for v in sounds.values() for c in v})), ', '.join(sounds)))
    return out


_COMMON = None


def sc_common():
    global _COMMON
    if _COMMON is None:
        _COMMON = frozenset(lib()['zh_common']) | frozenset(lib().get('zh_common_more') or '')     # 2.0.2: + everyday level-2 characters
    return _COMMON


def _gb1(ch):
    try:
        b = ch.encode('gb2312')
    except UnicodeEncodeError:
        return False
    return len(b) == 2 and 0xB0 <= b[0] <= 0xD7


def fix_move_text(sc, text, where, t):
    """F-STILL and F-THING on a hand-written move."""
    if 'F-STILL' not in sc.keep:
        lang = 'zh' if RX['han'].search(text) else 'en'
        for rx, rep in RX.get(('F-STILL', lang), []):
            new = rx.sub(fill(rep, t=fmt_t(t)), text)
            if new != text:
                sc.fixes.append((where, 'F-STILL', text, new))
                text = new
    return fix_text(sc, text, where, {}, codes=('F-THING', 'F-CENTRE'))


# ---------------------------------------------------------------- 3.5.3: the instants of a beat, the peak, the line's own second

def instants(text):
    """[(second, start, end)] of every instant a text names, in order: 'at 9.5s', '(2.4 s)', '第9秒', '9.5秒时'; never a
    range ('1.6–3.2秒') or a duration ('约1.5秒', 'for 2 s'). Ported from 3.6."""
    if not text:
        return []
    spans = [(m.start(), m.end()) for m in RX['ev_range'].finditer(text)]
    out = []
    for rx in (RX['ev_zh'], RX['ev_en']):
        for m in rx.finditer(text):
            a = m.start(1)
            if any(x <= a < y for x, y in spans):
                continue
            if rx is RX['ev_zh']:
                pre = re.sub(r'\s', '', text[max(0, a - 4):a])
                if any(pre.endswith(w) for w in ('停住', '持续', '保持', '长达', '整整', '过了', '约', '大约', '停了', '僵住', '屏住', '停顿', '静止')):
                    continue
            out.append((float(m.group(1)), m.start(1), m.end()))
    return sorted(set(out), key=lambda x: (x[1], x[0]))


def timed_clauses(text):
    """[(second, the words from this instant to the next one or the end of its sentence)]."""
    ins = instants(text)
    out = []
    for k, (t, a, e) in enumerate(ins):
        nxt = ins[k + 1][1] if k + 1 < len(ins) else len(text)
        seg = text[e:nxt]
        m = re.search(r'[。.!?！？](?:\s|$)|[。！？]', seg)
        if m:
            seg = seg[:m.start()]
        seg = re.sub(r'^[\s,，:：)）]*(?:时|起|的时候)?[\s,，:：]*', '', seg)
        seg = re.sub(r'^\s*,?\s*', '', seg)
        out.append((t, seg))
    return out


def first_clause(body):
    """The words of a timed event up to its first clause break: the event itself, before any elaboration."""
    return re.split(r'[，,；;：:。.!?！？]', body, 1)[0]


def prep_at_head(body, lang):
    """A preparation verb at the head of an event's first clause."""
    fc = first_clause(body)
    m = RX['prep_' + lang].search(fc)
    if not m or not prep_is_verb(fc, m, lang):
        return None
    head = m.start() <= max(12 if lang == 'en' else 4, 0.5 * len(fc))
    then = RX['then_' + lang].search(body, m.end())
    return m if (head or then) else None


PREP_NOT_VERB_EN = re.compile(r"\b(?:the|a|an|his|her|its|their|my|your|our|this|that|from|of|into|in|on|out|after|during|with)\s+$", re.I)


def prep_is_verb(fc, m, lang):
    """4.0 B23 (u2: "rises from the crouch" read as a preparation): the match is a verb only when no article, possessive
    or preposition stands just before it ("from the crouch" is a noun) and no other verb of the subject comes first."""
    before = fc[:m.start()]
    if lang == 'en':
        noun_led = re.match(r'(?:hindquarters|haunches|hind legs|hips|weight)\b', m.group(0), re.I)
        if PREP_NOT_VERB_EN.search(before) and not noun_led:
            return False
        toks = re.findall(r"[a-z]+", before.lower())
        # a verb of the subject before it ("she rises ..."): a third-person verb after a pronoun or a tag
        if re.search(r"(?:\b(?:he|she|they|it)|@\w+(?:\s+'s)?)\s+(?:\w+ly\s+)?[a-z]+(?:s|es|ed)\b", before.lower()) and \
                not re.search(r"(?:\b(?:he|she|they|it)|@\w+)\s*$", before.lower().strip()):
            return False
        return True
    return not re.search(r'[从的在]\s*$', before)


def peak_split(text, t, lang):
    """F-PEAK auto-fix for the plain sequence form: 'at 9s the hind legs sink, then she rears' becomes 'at 8.5s the hind
    legs sink; at 9s she rears' (3.4's two events, 9.0 s and 9.5 s, reared in both takes). None when the form is not that."""
    gap = lib()['v353']['peak']['split_gap']
    for (tt, a, e) in instants(text):
        if abs(tt - t) > 0.05:
            continue
        lead = re.match(r'^[\s,，:：)）]*(?:时|起|的时候)?[\s,，:：]*', text[e:])
        bs = e + lead.end()
        stop = re.search(r'[。.!?！？；;](?:\s|$)|[。！？；]', text[bs:])
        be = bs + (stop.start() if stop else len(text) - bs)
        body = text[bs:be]
        fc = first_clause(body)
        m = RX['prep_' + lang].search(fc)
        if m and not prep_is_verb(fc, m, lang):
            m = None
        th = RX['then_' + lang].search(body, m.end()) if m else None
        if th:
            prep = body[:th.start()].rstrip(' ,，;；')
            main = body[th.end():].lstrip(' ,，')
        elif m and lang == 'zh' and len(fc) < len(body):
            # 后腿一沉，人立起来: the first clause is the preparation, the next one the main verb
            prep = fc
            main = body[len(fc):].lstrip(' ,，、')
        else:
            return None
        if not prep or not main:
            return None
        marker = text[_num_end(text, a):bs]
        if lang == 'en':
            return text[:a] + fmt_t(max(0.0, t - gap)) + marker + prep + '; at %ss ' % fmt_t(t) + main + text[be:]
        return text[:a] + fmt_t(max(0.0, t - gap)) + marker + prep + '；%s秒时' % fmt_t(t) + main + text[be:]
    return None


def _num_end(text, a):
    m = re.match(r'\d+(?:\.\d+)?', text[a:])
    return a + (m.end() if m else 0)


def speech_instants(text, lang):
    """The seconds at which the beat's own words say someone starts to speak ('at 25s he speaks', '25秒时他开口')."""
    out = []
    for t, body in timed_clauses(text):
        if RX['speech_' + lang].search(first_clause(body) if lang == 'en' else body[:16]):
            out.append(t)
    return out


def beat_key(sc, b):
    """The key event of a beat: `key` (a second, or true for the beat's main event), the peak's main event, or a
    full-power blow's contact. None when the beat has none."""
    k = b.get('key')
    evs = b.get('evs') or []
    if isinstance(k, (int, float)) and not isinstance(k, bool):
        return float(k)
    con = b.get('contact') if isinstance(b.get('contact'), dict) else {}
    main = None
    cl = timed_clauses(b.get('do_c') or '')
    if b.get('type') == 'hit' and cl:
        main = cl[-1][0]     # a combination peaks on its last blow
    for t, body in ([] if main is not None else cl):
        lang = 'zh' if RX['han'].search(body) else 'en'
        if not prep_at_head(body, lang):
            main = t
            break
    if main is None and evs:
        main = evs[0]
    if k is True or b.get('peak'):
        if main is not None:
            return main
        if isinstance(con.get('t'), (int, float)):
            return float(con['t'])
        return None
    if b.get('type') == 'hit' and (b.get('power') == 'full' or con.get('power') == 'full') and isinstance(con.get('t'), (int, float)):
        return float(con['t'])
    return None


def peak_fix(sc, B, key, i):
    """F-PEAK: a key event whose first
    clause opens on a preparation verb is split, the preparation half a second earlier as its own event; otherwise a
    CHECK names it for the writer."""
    src = B.get('do')
    if isinstance(src, dict):
        texts = dict(src)
    elif isinstance(src, str) and src:
        texts = {'_': src}
    else:
        return
    fixed, bad = {}, None
    for lg, tx in texts.items():
        if not isinstance(tx, str) or not tx:
            continue
        lang = 'zh' if RX['han'].search(tx) else 'en'
        for t, body in timed_clauses(tx):
            if abs(t - key) > 0.05:
                continue
            m = prep_at_head(body, lang)
            if m:
                new = None if 'F-PEAK' in sc.keep else peak_split(tx, key, lang)
                if new:
                    fixed[lg] = new
                else:
                    bad = m.group(0)
            break
    if fixed:
        texts.update(fixed)
        B['do'] = texts['_'] if '_' in texts else texts
        before = canon(src)
        B.do_c = canon(B['do'])
        B.evs = [x[0] for x in instants(B.do_c)]
        sc.fixes.append(('shot %d do' % (i + 1), 'F-PEAK', before, B.do_c))
    if bad:
        sc.checks.append(('shot %d' % (i + 1), 'F-PEAK', 'the key event at %s s opens on a preparation verb ("%s"); the model plays '
                          'the first verb ("the hind legs sink, then she rears" plays as sitting down). Write the main '
                          'verb first and the preparation as its own earlier event ("at 9.0s the hindquarters drop; at 9.5s she '
                          'rears")' % (fmt_t(key), bad)))


def thing_names(sc):
    """{key: [names]} of the scene's props and things: the key, the name and the tag in both languages, no article."""
    if getattr(sc, '_thing_names', None) is not None:
        return sc._thing_names
    out = {}
    for key in list(dict.fromkeys(list(sc.props) + list(sc.things))):
        th = sc.things.get(key) or {}
        names = {key.replace('_', ' ')}
        for k in ('name', 'tag'):
            for lg in ('en', 'zh'):
                nm = (T(th.get(k), lg) or '').strip()
                if nm:
                    names.add(nm)
                    if lg == 'en':
                        names.add(re.sub(r'^(?:the|a|an|her|his|their)\s+', '', nm, flags=re.I))
        out[key] = sorted(x for x in names if len(x) >= 2)
    sc._thing_names = out
    return out


def names_in(clause, names):
    low = clause.lower()
    for nm in names:
        nm = (nm or '').strip()
        if not nm:
            continue
        if RX['han'].search(nm):
            if nm in clause or (len(nm) >= 3 and nm[-2:] in clause):
                return True
            continue
        ws = [w for w in re.findall(r'[a-z]+', nm.lower()) if w not in ('the', 'a', 'an', 'of', 'and')]
        if ws and re.search(r'\b' + re.escape(ws[-1]) + r'(?:s|es)?\b', low):
            return True
    return False


def clause_thing(sc, b, clause):
    """The thing a clause names: a prop or thing of the scene (its key), or the beat's own free-text thing."""
    for key, names in thing_names(sc).items():
        if names_in(clause, names):
            return key
    th = b.get('thing')
    if th and not (isinstance(th, str) and th in sc.things):
        if names_in(clause, [canon(th), T(th, 'zh') if isinstance(th, dict) else '']):
            return canon(th)
    return None


def beat_clauses(b):
    out = [c for c in re.split(r'[,;.:]', b.get('do_c') or '') if c.strip()]
    out += [c for c in re.split(r'[，；。：]', b.get('do_z') or '') if c.strip()]
    return out


def hands_thing(sc, b, given=True):
    """F-SEEN: (the thing a person's hands work in this beat (put, set, open, wipe, slide...), whose hands); (None, None)
    when no hand works a thing. The hands belong to the clause's subject, else to the beat's own person."""
    if b.who is None:
        return None, None
    present = [p for p in dict.fromkeys([b.who, b['with']] + list(sc.cast) + list(sc.extras)) if p and p in sc.people]
    for c in beat_clauses(b):
        lang = 'zh' if RX['han'].search(c) else 'en'
        m = RX['hands_' + lang].search(c)
        if not m:
            continue
        th = clause_thing(sc, b, c)
        if not th:
            continue
        refs = [p for q, p in person_refs(sc, c[:m.start() + 1], present)]
        if not refs and not given:
            continue    # CineDance 1.2: "叠好的围巾" in a thing-only beat is no hand at work (no person named, none given)
        owner = refs[-1] if refs else b.who
        if owner and not sc.is_animal(owner):
            return th, owner
    return None, None


def shared_look(sc, b):
    """F-SEEN: the thing two people look at together ('both look at the pad', '两人都看着手靶'); None otherwise."""
    if b.who is None:
        return None
    present = [p for p in dict.fromkeys([b.who, b['with']] + list(sc.cast)) if p and p in sc.people]
    for c in beat_clauses(b):
        lang = 'zh' if RX['han'].search(c) else 'en'
        if not RX['look_' + lang].search(c):
            continue
        refs = {p for _, p in person_refs(sc, c, present)}
        if RX['shared_' + lang].search(c) or len(refs) >= 2:
            th = clause_thing(sc, b, c)
            if th:
                return th
    return None


# ---------------------------------------------------------------- beats

def words_of(line):
    if RX['han'].search(line):
        return len(RX['han'].findall(line)) / lib()['delivery']['rates']['zh_chars'] * 2.5
    return len(re.findall(r"[\w'’-]+", line))


def line_lang(sc, who, line):
    if RX['han'].search(line):
        return 'Mandarin'
    if RX['cyr'].search(line):
        return 'Russian'
    if RX['kana'].search(line):
        return 'Japanese'
    if RX['hangul'].search(line):
        return 'Korean'
    return sc.P(who).get('speech') or 'English'


def guess_dur(spec, raw):
    d = spec.get('dur')
    if isinstance(d, (int, float)) and math.isfinite(d) and d > 0:
        return float(d)
    if raw and all(isinstance(b.get('t'), (int, float)) for b in raw):
        return float(sum(b['t'] for b in raw))
    if spec.get('role') == 'hook' or spec.get('hook'):
        return 15.0
    if len(raw) <= 5 and any(b.get('type') in ('reveal', 'hit', 'confront') for b in raw) and not spec.get('continues'):
        return 15.0
    return 30.0


def split_beats(sc, raw):
    """More shots where the scene needs them, from the beats the agent wrote: the 7 shots per
    30 s film part, the 9:16 rhythm by role, a reaction for a line that has none, an insert on a turn."""
    if getattr(sc, 'mode', 'scene') in ('face', 'pass'):
        return raw
    L = lib()
    SP = L['split']
    lang = sc.lang
    spec = sc.spec
    dur = guess_dur(spec, raw)
    need = 0
    if isinstance(spec.get('min_shots'), int):
        need = spec['min_shots']
    elif spec.get('role') in SP['roles']:
        need = int(math.ceil(SP['roles'][spec['role']] * dur))
        if spec.get('role') == 'hook':
            # a hook
            # shot lasts 2 s or more, so the floor is the clip's length over 2
            need = min(need, int(dur // lib()['v353']['cut']['hook_min']))
    elif spec.get('part') or spec.get('continues') or sc.film:
        need = int(math.ceil(SP['film_per_30'] * dur / 30.0))
    # never add more shots than the lines leave room for (u1: a 15 s hook got shots of 1 s around two long lines)
    room_n = shot_room(sc, raw, dur)
    if need > room_n >= len(raw):
        sc.fixes.append(('FORMAT', 'F-SHOTS', 'the role asks %d shots' % need,
                         '%d shots: the lines leave no room for more shots of 2 s or more' % room_n))
        need = room_n
    out = [dict(b) for b in raw]
    added = []

    def partner_of(b):
        w = b.get('with')
        if w:
            return w
        sp = b.get('who')
        if isinstance(b.get('say'), list) and b['say'] and isinstance(b['say'][0], (list, tuple)):
            sp = sp or b['say'][0][0]
        others = [c for c in sc.cast if c != sp]
        return others[0] if others else None

    def has_lines(b):
        return bool(b.get('say'))

    def insert_after(i, nb, why):
        p = out[i]
        if isinstance(p.get('t'), (int, float)):
            half = p['t'] / 2.0
            p['t'] = half
            nb['t'] = half
        p['_split'] = True
        nb['_split'] = True
        nb['_src'] = p.get('_src', i)
        nb['_part'] = 1
        nb['roll'] = raw[nb['_src']].get('roll_split', 0) if nb['_src'] < len(raw) else 0
        nb['reroll_avoid'] = raw[nb['_src']].get('reroll_avoid_split') if nb['_src'] < len(raw) else None
        if nb['_src'] < len(raw) and isinstance(raw[nb['_src']].get('force_split'), dict):
            nb['force'] = dict(raw[nb['_src']]['force_split'])
        out.insert(i + 1, nb)
        added.append('%s after beat %d' % (why, p.get('_n', i + 1)))

    for k, b in enumerate(out):
        b['_n'] = k + 1
        b['_src'] = k
        b['_part'] = 0
    # the splits the first pass of resolve asked for (spec `_splits`, never written by hand):
    # a beat whose speakers no set-up sees together gets one shot per speaker; a beat whose emergence and line no set-up
    # shows together gets a wordless emergence shot before the line
    spl = spec.get('_splits') or {}
    if spl:
        nout = []
        for b in out:
            want = spl.get(str(b['_src'])) or spl.get(b['_src'])
            parts = split_lines(sc, b) if (want or {}).get('kind') == 'lines' else (
                split_emerge(sc, b, want) if (want or {}).get('kind') == 'emerge' else [b])
            if len(parts) > 1:
                added.append('%s of beat %d' % ('a shot per speaker' if want['kind'] == 'lines' else 'an emergence shot before the line', b['_n']))
            nout += parts
        out = nout
    # 9:16 short drama: an insert on each turn that carries a thing; 4.0 B48: only to reach the shot count, never once
    # the beats meet it (u1: an insert added although min_shots was met)
    authored = not engine_cuts(spec)
    if authored and need > len(out):
        sc.checks.append(('scene', 'B-COUNT', 'the %s asks %d shots and the beats give %d; the engine adds none on its own '
                          '(cuts: "authored"). Advice: add a beat where a look, a line or a reaction needs its own shot, '
                          'or set cuts: "engine"' % ('min_shots' if isinstance(spec.get('min_shots'), int) else 'role', need, len(out))))
        need = 0
    if sc.vertical and spec.get('inserts', True) and len(out) < need:
        i = 0
        while i < len(out) and len(out) < need:
            b = out[i]
            nxt = out[i + 1] if i + 1 < len(out) else None
            if i >= 1 and b.get('type') in ('reveal', 'confront', 'hit') and b.get('thing') and not b.get('_split') \
                    and not (nxt and nxt.get('type') in ('detail', 'handover')):
                th = b['thing']
                # the added beats carry both languages, so both builds read the same words
                if isinstance(th, str) and th in sc.things:
                    lab = {lg: T(sc.things[th].get('tag') or sc.things[th].get('name') or th, lg) for lg in ('en', 'zh')}
                else:
                    lab = {lg: T(th, lg) for lg in ('en', 'zh')}
                insert_after(i, {'type': 'detail', 'who': b.get('who'), 'thing': th, '_auto': True,
                                 'do': {lg: fill(T(SP['insert'], lg), thing=lab[lg]) for lg in ('en', 'zh')}}, 'an insert on the turn')
                i += 1
            i += 1
    # 2.4.0 (C): one or two events per shot, an action shot 3 s or less, the spectacular moment its own shot
    if engine_cuts(spec):
        dense_split(sc, out, raw, dur, added, 'dense')
    # more shots for the part's rhythm: reactions first, then second set-ups of the longest beats
    guard = 0
    while len(out) < need and guard < 60:
        guard += 1
        best = None
        for i, b in enumerate(out):
            if b.get('_split'):
                continue
            nxt = out[i + 1] if i + 1 < len(out) else None
            p = partner_of(b)
            if p in sc.inert:
                p = None    # a dead or unconscious partner gets no reaction shot
            t = b.get('t') if isinstance(b.get('t'), (int, float)) else dur / max(1, len(out))
            if has_lines(b) and p and not (nxt and nxt.get('who') == p):
                score = 10 + t
                kind = 'reaction'
            elif t >= (2.0 if spec.get('role') in ('hook', 'cliffhanger') else 3.5):
                score = t
                kind = 'second'
            else:
                continue
            if best is None or score > best[0]:
                best = (score, i, kind, p)
        if best is None:
            break
        _, i, kind, p = best
        b = out[i]
        if kind == 'reaction':
            insert_after(i, {'type': 'listen', 'who': p, 'with': b.get('who'),
                             'do': {lg: fill(T(SP['reaction'], lg), who=sc.label(p)) for lg in ('en', 'zh')}}, 'a reaction shot of %s' % p)
        else:
            insert_after(i, {'type': b.get('type') if b.get('type') not in ('establish',) else 'listen', 'who': b.get('who'),
                             'with': b.get('with'), 'thing': b.get('thing'), 'cut': 'hard',
                             'do': dict(SP['second'])}, 'a second set-up')
    # 2.4.0 (C): at least one cut per 3 s of story (10 per 30 s, 5 per 15 s)
    if engine_cuts(spec):
        dense_split(sc, out, raw, dur, added, 'cuts')
    # EVERY generation opens on one 0.5 s wide shot of the whole place in
    # which every person present stands at their own spot (named left to right against the marks); then the scene
    # starts. The first of a scene, a change of place and a continuation of the same place alike; only `opener: false`
    # switches it off. The opener takes no seconds from the beats' asked lengths (_allocate carves it out of shot 2).
    sc.opener_mode = opener_plan(sc, out)
    if sc.opener_mode == 'insert':
        first = out[0]
        OD = lib()['v403']['opener']     # a 1 s service shot (the model's first cut lands at about 1.2 s; asked at 1.5 s it ran to 2.2 s)
        nb = {'type': 'establish', 'who': first.get('who'), 'with': first.get('with') or (first.get('to') if isinstance(first.get('to'), str) else None),
              'do': {k: lib()['v40_int']['opener_do'][k] for k in ('en', 'zh')}, '_opener_shot': True, '_auto': True, '_split': True,
              '_src': first.get('_src', 0), '_part': 1, '_n': 0, 'cut': 'hard', 't': OD['t'],
              'roll': raw[0].get('roll_split', 0) if raw else 0}
        out.insert(0, nb)
        added.append('a %s s opener from the card\'s viewpoint before beat 1 (every generation opens on everyone at their '
                     'spots; the edit trims it away)' % fmt_t(OD['t']))
    if added:
        sc.fixes.append(('FORMAT', 'F-SHOTS', '%d beats' % len(raw), '%d shots: %s' % (len(out), '; '.join(added))))
    return out


# 2.4.0 (C): the margins of a density cut (the engine's own cuts keep 1.0 s after, 1.0 s / 1.5 s before): an ordinary
# event 0.6 s after the cut, the key event and a line's first word 1.0 s after; 0.4 s before (the key event 0.8 s, an
# impact in an action beat 0.3 s: the cut just after an impact); cuts on half seconds; parts 2 s (action 1.5 s)
LAYOUT_M = {'after': 0.6, 'after_key': 1.0, 'before': 0.4, 'before_key': 0.8, 'before_contact': 0.3, 'part': 2.0,
            'part_action': 1.5, 'grid': 0.5, 'shift': 0.6}
LAYOUT_ACTION = ('hit', 'confront', 'chase', 'run', 'fight')
LAYOUT_SPECTACLE = re.compile(r"\b(?:falls?|fell|crash\w*|splash\w*|launch\w*|topples?|collaps\w*|plunges?|bursts?|"
                              r"slams?|drops? flat|goes over|flips?|explod\w*|shatter\w*)\b|摔|栽|倒在|溅|冲出|撞|砸|翻过|炸|碎", re.I)


def layout_plan(spec):
    """2.4.0 (C): `shot_layout: "plan"` keeps the 2.3.2 shot layout (no density cuts, no cut-per-3-s rule, no layout
    CHECKs); "live" (the default) cuts."""
    return isinstance(spec, dict) and str(spec.get('shot_layout') or '').lower() == 'plan'


def engine_cuts(spec):
    """CineDance 1.2: the engine adds shots of its own (density cuts, a cut per 3 s, shot counts by role, reaction and
    second set-ups, 9:16 inserts) and leans sizes closer only when the spec asks: `cuts: "engine"` (or the old
    `shot_layout: "live"` without `cuts`). The default `cuts: "authored"`: every cut is a beat the writer gave a reason
    for; a shot count the role asks for and the beats do not reach is a CHECK, never a filler shot."""
    if not isinstance(spec, dict):
        return False
    c = str(spec.get('cuts') or '').lower()
    if c:
        return c == 'engine' and not layout_plan(spec)
    if str(spec.get('shot_layout') or '').lower() == 'live':
        return True
    # the environment's default (SCENE_CUTS=engine keeps the 2.4.0 behaviour, as the 2.4.x tests expect)
    return not layout_plan(spec) and os.environ.get('SCENE_CUTS', 'authored').lower() == 'engine'


def layout_action(sc, b):
    sp = sc.spec if isinstance(sc.spec, dict) else {}
    return sp.get('register') == 'action' or sp.get('genre') == 'action' or b.get('type') in LAYOUT_ACTION


def _say_items(b):
    say = b.get('say')
    if isinstance(say, list):
        return list(say)
    return [say] if say else []


def _item_t(it):
    if isinstance(it, dict):
        t = it.get('t', it.get('at'))
        return float(t) if isinstance(t, (int, float)) and not isinstance(t, bool) else None
    if isinstance(it, (list, tuple)) and len(it) > 3 and isinstance(it[3], (int, float)):
        return float(it[3])
    return None


def _item_words(it):
    ln = it.get('line') if isinstance(it, dict) and 'line' in it else (it[1] if isinstance(it, (list, tuple)) and len(it) > 1 else it)
    if isinstance(ln, dict):
        return max(words_of(T(ln, 'en')), words_of(T(ln, 'zh')))
    return words_of(str(ln or ''))


def raw_events(b):
    """2.4.0 (C): the timed instants of a raw beat (do, by, leak, lands, turn, each line's start), its key seconds and
    its line windows [(start or None, seconds)]."""
    ev = [x[0] for x in instants(canon(b.get('do')))]
    acts, keys = act_seconds(b)
    ev += acts
    lines = []
    fast = lib()['delivery']['rates']['fast']
    st = b.get('say_t') if isinstance(b.get('say_t'), (int, float)) else None
    for k, it in enumerate(_say_items(b)):
        t = _item_t(it)
        if t is None and k == 0:
            t = st
        w = max(1, int(math.ceil(_item_words(it) / fast - 1e-9)))
        lines.append((t, w))
        if t is not None:
            ev.append(t)
    k = b.get('key')
    if isinstance(k, (int, float)) and not isinstance(k, bool):
        keys.append(float(k))
    ct = b.get('contact')
    if b.get('peak') and isinstance(ct, dict) and isinstance(ct.get('t'), (int, float)):
        keys.append(float(ct['t']))
    return sorted(set(round(x, 2) for x in ev)), sorted(set(keys)), lines


def spectacle_shot(sc, b):
    """2.4.2: a spectacle shot of a fight clip (fight_clip): a fall, a crash, a splash, a hit on the place, with no task
    toward a partner: no line, no `by` and no `wants` in the shot, and every timed clause of its `do` (else the whole `do`)
    names the spectacle (LAYOUT_SPECTACLE) in English or in Chinese. It asks no task (F-TASK)."""
    if not fight_clip(getattr(sc, 'spec', None)) or b.lines or b.get('opener_shot'):
        return False
    if canon(b.get('by')) or canon(b.get('wants')):
        return False
    hit = False
    for txt in (canon(b.get('do')), T(b.get('do'), 'zh') if isinstance(b.get('do'), dict) else ''):
        if not txt:
            continue
        cl = [x for _, x in timed_clauses(txt)] or [txt]
        zh_ = bool(RX['han'].search(txt))
        if not all(LAYOUT_SPECTACLE.search(x) and act_side('' if zh_ else x, x if zh_ else '') != 'face' for x in cl):
            return False     # (a face that falls, a look, is no spectacle)
        hit = True
    return hit


def spectacle_t(b, keys):
    """the second of the beat's spectacular moment: the peak's key event, else a fall, crash, splash or launch."""
    if b.get('peak') and keys:
        return max(keys)
    hits = [t for t, txt in timed_clauses(canon(b.get('do'))) if LAYOUT_SPECTACLE.search(txt)]
    hits += [t for t, txt in timed_clauses(T(b.get('do'), 'zh')) if LAYOUT_SPECTACLE.search(txt)] if isinstance(b.get('do'), dict) else []
    return max(hits) if hits else None


def _tail_do(b, c):
    """(head, tail) do texts of a density cut at c; a tail with no words of its own (its event is an acting item or a
    line) takes the beat's untimed opening, the situation the shot still shows."""
    hd, tl = _do_split(b.get('do'), _text_cut(b, c))
    if not canon(tl):
        ev, _, lines = raw_events(b)
        lead, _ = _do_split(b.get('do'), -1.0)
        if canon(lead) and canon(lead) != canon(b.get('do')) and [x for x in ev if x >= c]:
            tl = lead
    return hd, tl


def _text_cut(b, c):
    """the second to cut the do text at so that its words split where the events do (split_text_at sends an instant up to
    0.6 s before its second to the tail; a density cut keeps an event 0.3 s or more before it in the first part)."""
    after = [x[0] for x in instants(canon(b.get('do'))) if x[0] >= c - 1e-6]
    return (min(after) + 0.55) if after else c + 0.6


def layout_gap_advice(sc, b, evs):
    """the seconds to move so a density cut fits in shot b: for each pair of neighbouring events the first cut on the
    half-second grid after the earlier one (and after a line that ends there), and how far the later event and the ones
    after it move to sit after that cut; the smallest move wins."""
    M = LAYOUT_M
    act = layout_action(sc, b)
    keys = set([b.key] if b.key is not None else []) | set(b.akeys or [])
    hits = set(contact_ts(sc, b)) if act else set()
    fast = lib()['delivery']['rates']['fast']
    lines = []
    for k, ln in enumerate(b.lines or []):
        t = (b.line_t or [None] * (k + 1))[k] if k < len(b.line_t or []) else None
        if t is not None:
            lines.append((float(t), max(1, int(math.ceil(words_of(ln[1] if isinstance(ln[1], str) else canon(ln[1])) / fast - 1e-9)))))
    lts = [t for t, w in lines]
    pts = sorted(set(list(evs) + lts))
    pmin = M['part_action'] if act else M['part']
    ts, te = float(b.ts), float(b.te)
    best = None
    for x, y in zip(pts, pts[1:]):
        lo = x + (M['before_key'] if x in keys else (M['before_contact'] if x in hits else M['before']))
        lo = max([lo, ts + pmin] + [t + w + 0.7 for t, w in lines if t <= x])
        c = math.ceil(lo / M['grid'] - 1e-6) * M['grid']
        d = round(c + (M['after_key'] if (y in keys or y in lts) else M['after']) - y, 1)
        more = round(max(0.0, c + pmin - te), 1)
        cost = max(0.0, d) + more
        if best is None or cost < best[0]:
            best = (cost, y, c, d, more)
    if best is None:
        return 'give the beat more seconds (each part of a cut lasts %s s or more)' % fmt_t(pmin)
    _, y, c, d, more = best
    out = 'a cut at %s s fits if the events from %s s on move %+.1f s' % (fmt_t(c), fmt_t(y), max(0.0, d))
    if more > 0:
        out += ' and the beat runs %s s longer (each part lasts %s s or more)' % (fmt_t(more), fmt_t(pmin))
    return out + '; or give the event at %s s its own beat' % fmt_t(y)


def shift_raw(b, c, d):
    """2.4.0 (C): a copy of raw beat b whose seconds at or after c move by d (do, by, leak, lands, turn, sfx in both
    languages; the lines' t and say_t; key; contact.t)."""
    def mv(tx):
        if not isinstance(tx, str) or not tx:
            return tx
        for t, a, e in sorted(instants(tx), key=lambda x: -x[1]):
            if t >= c - 1e-6:
                tx = tx[:a] + fmt_t(round(t + d, 1)) + tx[_num_end(tx, a):]
        return tx

    def mvf(v):
        if isinstance(v, dict):
            return {k: (mv(x) if k in ('en', 'zh') else (mvf(x) if k in ('text', 'by') else x)) for k, x in v.items()}
        return mv(v)

    def num(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool) and x >= c - 1e-6
    nb = dict(b)
    for k in ('do', 'by', 'leak', 'lands', 'sfx'):
        if nb.get(k) is not None:
            nb[k] = mvf(nb[k])
    tn = nb.get('turn')
    if isinstance(tn, dict):
        tn = dict(tn)
        if num(tn.get('t')):
            tn['t'] = round(tn['t'] + d, 1)
        if tn.get('by') is not None:
            tn['by'] = mvf(tn['by'])
        nb['turn'] = tn
    if isinstance(nb.get('say'), list):
        nb['say'] = [dict(it, t=round(it['t'] + d, 1)) if isinstance(it, dict) and num(it.get('t')) else it for it in nb['say']]
    elif isinstance(nb.get('say'), dict) and num(nb['say'].get('t')):
        nb['say'] = dict(nb['say'], t=round(nb['say']['t'] + d, 1))
    if num(nb.get('say_t')):
        nb['say_t'] = round(nb['say_t'] + d, 1)
    if num(nb.get('key')):
        nb['key'] = round(nb['key'] + d, 1)
    if isinstance(nb.get('contact'), dict) and num(nb['contact'].get('t')):
        nb['contact'] = dict(nb['contact'], t=round(nb['contact']['t'] + d, 1))
    return nb


def shift_fits(b, c, d, e):
    """the shifted seconds stay inside the beat: its events and key the margins before its end, its lines' windows too."""
    C = lib()['v353']['cut']
    ev, keys, lines = raw_events(b)
    et = b.get('_tail_s') if b.get('_tail_s') is not None else C['event_tail']
    kt = b.get('_tail_k') if b.get('_tail_k') is not None else C['key_tail']
    if any(x > e - et + 1e-6 for x in ev if x >= c) or any(k > e - kt + 1e-6 for k in keys if k >= c):
        return False
    return all(t + w + 0.7 <= e + 1e-6 for t, w in lines if t is not None and t >= c)


def contact_ts(sc, b):
    """2.4.0 (C): the seconds of the impacts of an action beat: its `contact` and the timed clauses with a blow verb."""
    out = []
    ct = b.get('contact')
    if isinstance(ct, dict) and isinstance(ct.get('t'), (int, float)) and not isinstance(ct.get('t'), bool):
        out.append(float(ct['t']))
    for t, txt in timed_clauses(canon(b.get('do'))):
        if RX['hit'].search(txt):
            out.append(float(t))
    return sorted(set(out))


def _cut_ok(sc, b, s, e, c, first):
    """the margin that cut c of beat b (window s–e) keeps before it (None: no cut there): each part 2 s or more (an
    action beat 1.5 s); an ordinary event 0.6 s after the cut, the key event (and the turn) and a line's first word 1.0 s
    after; the event before it 0.4 s (the key event 0.8 s, an impact in an action beat 0.3 s); a line before the cut ends
    0.7 s before it; an untimed line blocks; both do texts are non-empty."""
    M = LAYOUT_M
    act = layout_action(sc, b)
    pmin = M['part_action'] if act else M['part']
    lo = s + (1.0 if first else 0.0)
    if c - lo < pmin - 1e-6 or e - c < pmin - 1e-6:
        return None
    ev, keys, lines = raw_events(b)
    if not [x for x in ev if x >= c]:
        return None
    hits = contact_ts(sc, b) if act else []
    line_ts = [t for t, w in lines if t is not None]
    for x in ev:
        if x >= c:
            need = M['after_key'] if (any(abs(x - k) < 1e-6 for k in keys) or any(abs(x - t) < 1e-6 for t in line_ts)) else M['after']
            if x < c + need - 1e-6:
                return None
        else:
            need = M['before_contact'] if any(abs(x - h) < 1e-6 for h in hits) else (
                M['before_key'] if any(abs(x - k) < 1e-6 for k in keys) else M['before'])
            if x > c - need + 1e-6:
                return None
    if any(k < c and k > c - M['before_key'] + 1e-6 and not any(abs(k - h) < 1e-6 for h in hits) for k in keys):
        return None
    for t, w in lines:
        if t is None:
            return None   # an untimed line has no window to keep clear of the cut
        if t < c and t + w + 0.7 > c + 1e-6:
            return None
    hd, tl = _tail_do(b, c)
    if not (canon(hd) and canon(tl)):
        return None
    before = [x for x in ev if x < c]
    if before and any(abs(before[-1] - h) < 1e-6 for h in hits):
        return M['before_contact']
    return M['before']

def _cut_beat(sc, raw, b, c, s, margin=None):
    """two parts of beat b cut at c (a second of the scene); the do's words, the timed acting items and the lines go with
    the part their second falls in; the task stays with the first part; the second part has no force (force_split
    only), so the engine chooses its set-up and size."""
    margin = LAYOUT_M['before'] if margin is None else margin
    hd, tl = _tail_do(b, c)
    head, tail = dict(b), dict(b)
    head['do'], tail['do'] = hd, tl
    head['t'], tail['t'] = c - s, float(b['t']) - (c - s)
    for k in ('by', 'leak', 'lands', 'turn'):
        # an acting item goes with the part that holds its second (the cut margins read it there); the turn keeps its words
        v = b.get(k)
        if v is None:
            continue
        if isinstance(v, dict) and isinstance(v.get('t'), (int, float)) and not isinstance(v.get('t'), bool):
            t = float(v['t'])
        else:
            w = v.get('by') if (k == 'turn' and isinstance(v, dict)) else (v.get('text') if isinstance(v, dict) and v.get('who') is not None else v)
            ins = instants(canon(w)) if w else []
            t = ins[0][0] if ins else None
        (head if (t is not None and t >= c - 1e-6) else tail).pop(k, None)
    items = _say_items(b)
    if items:
        hi = [it for it in items if _item_t(it) is None or _item_t(it) < c]
        ti = [it for it in items if it not in hi]
        if isinstance(b.get('say'), list):
            head['say'], tail['say'] = hi, ti
        else:
            head['say'], tail['say'] = (b['say'], []) if hi else ([], b['say'])
        for x in (head, tail):
            if not x['say']:
                x.pop('say', None)
                x.pop('say_t', None)
    ev, keys, _ = raw_events(b)
    kt = max(keys) if keys else None
    for k in ('peak', 'key', 'contact'):
        if k in b:
            (head if (kt is not None and kt >= c) else tail).pop(k, None)
    con = b.get('contact') if isinstance(b.get('contact'), dict) else None
    if b.get('type') == 'hit' and con and isinstance(con.get('t'), (int, float)) and float(con['t']) < c:
        # 2.4.0: the blow lands in the first part, so the contact and its body words stay there; the second part shows
        # what the blow did (a fall, a crash), framed on the one it lands on when its words start with them
        head['contact'] = b['contact']
        for k in ('contact', 'power', 'contacts', 'target'):
            tail.pop(k, None)
        tail['type'] = 'confront'
        d0 = tail.get('do')
        txt = d0.get('en') or d0.get('zh') if isinstance(d0, dict) else (d0 or '')
        tags = re.findall(r'@[A-Za-z0-9_]+', txt or '')
        on = con.get('on') or b.get('with')
        if tags and tags[0] == on and on != b.get('who'):
            tail['who'], tail['with'], tail['to'] = on, b.get('who'), b.get('who')
    # a tail whose do is only the beat's untimed opening carries its act in its own words (the act's second printed)
    lead, _ = _do_split(b.get('do'), -1.0)
    if canon(tail.get('do')) == canon(lead) and not [x for x in instants(canon(tail.get('do')))]:
        for k in ('by', 'lands', 'leak'):
            v = tail.get(k)
            if isinstance(v, dict) and isinstance(v.get('en'), str) and isinstance(v.get('zh'), str) and instants(v['en']):
                d0 = tail['do'] if isinstance(tail['do'], dict) else {'en': tail['do'], 'zh': tail['do']}
                wy = tail.get('why') if k == 'by' else None
                wy = {lg: (wy.get(lg) if isinstance(wy, dict) else wy) for lg in ('en', 'zh')} if wy else {}
                # the act's cause goes with it (it printed beside the act before the cut)
                tail['do'] = {lg: d0.get(lg, '').rstrip(' .。;；') + ('；' if lg == 'zh' else '; ') + v[lg].rstrip(' .。')
                              + (('——' if lg == 'zh' else ' — ') + wy[lg] if wy.get(lg) else '') for lg in ('en', 'zh')}
                tail.pop(k, None)
                break
    task = ('why', 'wants', 'against')
    for k in ('listens', 'status', 'feel') + (() if ('by' in tail and 'by' not in head) else task):
        tail.pop(k, None)
    if 'by' in tail and 'by' not in head:
        for k in task:
            head.pop(k, None)     # the task prints with its act (by): both go to the part that holds the act's second
    head.pop('end', None)
    tail.pop('cross', None)
    src = b.get('_src', 0)
    tail.pop('force', None)
    if src < len(raw) and isinstance(raw[src].get('force_split'), dict):
        tail['force'] = dict(raw[src]['force_split'])
    tail['roll'] = raw[src].get('roll_split', 0) if src < len(raw) else 0
    tail['reroll_avoid'] = raw[src].get('reroll_avoid_split') if src < len(raw) else None
    head['_split'] = tail['_split'] = True
    for k in ('_tail_s', '_tail_k'):
        tail.pop(k, None)
        if b.get(k) is not None:
            tail[k] = b[k]      # the part before an earlier density cut keeps that cut's margin
    head['_tail_s'] = margin
    head['_tail_k'] = margin if margin == LAYOUT_M['before_contact'] else LAYOUT_M['before_key']   # the cut just after an impact
    tail['_head_s'], tail['_head_k'] = LAYOUT_M['after'], LAYOUT_M['after_key']
    new, nc = head.pop('_shift_new', None), head.pop('_shift_cut_new', None)
    tail.pop('_shift_new', None)
    tail.pop('_shift_cut_new', None)
    tail.pop('_shift', None)
    tail.pop('_shift_cut', None)
    if new:
        tail['_shift'], tail['_shift_cut'] = new, nc      # NOTE F-SHIFT (layout_checks names the shot)
    pm = LAYOUT_M['part_action'] if layout_action(sc, b) else LAYOUT_M['part']
    head['_pmin'] = tail['_pmin'] = pm
    tail['_part'] = int(b.get('_part', 0)) + 1
    tail['_dense'] = True
    tail['cut'] = 'hard'
    return head, tail


def dense_split(sc, out, raw, dur, added, what):
    """2.4.0 (C): 'dense' cuts a beat at an event boundary while a part holds 3 or more events, an action part runs over
    3 s or the spectacular moment shares its shot; 'cuts' cuts the longest beats until the story has a cut per 3 s.
    Only beats with seconds of their own; a cut that breaks a margin is never made (the CHECK reports it)."""
    if not out or not all(isinstance(b.get('t'), (int, float)) and not isinstance(b.get('t'), bool) for b in out):
        return
    if getattr(sc, 'mode', 'scene') != 'scene' or not isinstance(sc.spec, dict):
        return
    opener = sc.spec.get('opener', True) is not False

    margins_ = {}

    def _shifted(b, c, i):
        m, d, b2 = margins_[i][c]
        if d:
            ev0 = [x for x in raw_events(b)[0] if x >= c - 1e-6]
            b2 = dict(b2, _shift_new=[(x, round(x + d, 1)) for x in ev0], _shift_cut_new=c)
        return b2, c

    def starts():
        acc, st = 0.0, []
        for b in out:
            st.append(acc)
            acc += float(b['t'])
        return st

    def cands(i):
        st = starts()
        b = out[i]
        s, e = st[i], st[i] + float(b['t'])
        g = LAYOUT_M['grid']
        grid = [k * g for k in range(int(math.floor(s / g)) + 1, int(math.ceil(e / g)))]
        first = opener and i == 0
        margins_[i] = {}
        for c in grid:
            m = _cut_ok(sc, b, s, e, c, first)
            if m is not None:
                margins_[i][c] = (m, 0.0, b)
                continue
            for k in range(1, int(round(LAYOUT_M['shift'] * 10)) + 1):
                d = k / 10.0
                b2 = shift_raw(b, c, d)
                if not shift_fits(b2, c, d, e):
                    break
                m = _cut_ok(sc, b2, s, e, c, first)
                if m is not None:
                    margins_[i][c] = (m, d, b2)
                    break
        return s, e, sorted(margins_[i])

    def bad(b, s, e, i):
        ev, keys, _ = raw_events(b)
        lo = s + (1.0 if (opener and i == 0) else 0.0)
        sp = spectacle_t(b, keys)
        alone = sp is not None and any(x < sp - 1e-6 for x in ev)
        return (len(ev) >= 3, layout_action(sc, b) and e - lo > 3.0 + 1e-6, alone)

    if what == 'dense':
        i, guard = 0, 0
        while i < len(out) and guard < 80:
            guard += 1
            b = out[i]
            s, e, cs = cands(i)
            flags = bad(b, s, e, i)
            if not any(flags) or not cs:
                i += 1
                continue
            ev, keys, _ = raw_events(b)
            sp = spectacle_t(b, keys)
            sp_any = sp if sp is not None else None

            def score(c):
                h = [x for x in ev if x < c]
                t = [x for x in ev if x >= c]
                sc_ = 0
                if sp_any is not None and t and abs(t[0] - sp_any) < 1e-6:
                    sc_ += 4      # the spectacular moment opens its own shot
                sc_ += (len(h) <= 2) + (len(t) <= 2)
                sc_ -= abs(c - (s + e) / 2.0) / 10.0 + margins_[i][c][1]     # the smaller shift first
                return sc_
            c = max(cs, key=score)
            head, tail = _cut_beat(sc, raw, *_shifted(b, c, i), s=s, margin=margins_[i][c][0])
            out[i:i + 1] = [head, tail]
            added.append('a cut at %s s in beat %d (%s)' % (fmt_t(c), b.get('_n', i + 1), ', '.join(
                w for w, f in zip(('3 or more events', 'an action shot over 3 s', 'the spectacular moment its own shot'), flags) if f)))
    else:
        need = int(math.ceil(dur / 3.0 - 1e-6))
        guard = 0
        while len(out) - 1 < need and guard < 40:
            guard += 1
            best = None
            for i, b in enumerate(out):
                s, e, cs = cands(i)
                if not cs:
                    continue
                c = min(cs, key=lambda c: abs(c - (s + e) / 2.0))
                key = (e - s, -i)
                if best is None or key > best[0]:
                    best = (key, i, c, s)
            if best is None:
                break
            _, i, c, s = best
            b = out[i]
            cands(i)
            head, tail = _cut_beat(sc, raw, *_shifted(b, c, i), s=s, margin=margins_[i][c][0])
            out[i:i + 1] = [head, tail]
            added.append('a cut at %s s in beat %d (a cut per 3 s)' % (fmt_t(c), b.get('_n', i + 1)))


def split_text_at(text, t_cut):
    """(head, tail) of a do text cut before its first instant at or after t_cut (that instant's words and the
    rest go to the tail); (text, '') when no instant is there."""
    if not isinstance(text, str) or not text:
        return text, ''
    ins = [x for x in instants(text) if x[0] >= t_cut - 0.6]
    if not ins:
        return text, ''
    a = ins[0][1]
    m = re.search(r'(?:(?:\b(?:and|then)\s+)?\b(?:[Aa]t|[Ff]rom|[Bb]y)\s*|第\s*)$', text[:a])
    cut = m.start() if m else a
    head = text[:cut].rstrip(' ,;，；、')
    tail = text[cut:].strip()
    if tail and tail[0].islower():
        tail = tail[0].upper() + tail[1:]
    if head and not head.endswith(('.', '。', '!', '?', '！', '？')):
        head += '。' if RX['han'].search(head) else '.'
    return head, tail


def _do_split(do, t_cut):
    if isinstance(do, dict):
        hs, ts_ = {}, {}
        for k, v in do.items():
            if k in ('en', 'zh') and isinstance(v, str):
                hs[k], ts_[k] = split_text_at(v, t_cut)
            else:
                hs[k] = ts_[k] = v
        return hs, ts_
    return split_text_at(do, t_cut)


ACT_KEYS = ('by', 'wants', 'against', 'why', 'leak', 'turn', 'lands', 'listens', 'peak', 'key', 'contact', 'status')


def split_lines(sc, b):
    """a beat whose lines two speakers say, which no set-up sees together, becomes one beat per speaker
    (in line order): each keeps its own line(s); the do's words from the next speaker's line on go with that line; the
    task stays with the first; the time is shared by the words."""
    say = b.get('say')
    items = say if isinstance(say, list) else [say]
    groups = []
    for it in items:
        sp = (it.get('who') if isinstance(it, dict) and 'line' in it else (it[0] if isinstance(it, (list, tuple)) and it else None)) or b.get('who')
        if groups and groups[-1][0] == sp:
            groups[-1][1].append(it)
        else:
            groups.append((sp, [it]))
    if len(groups) < 2:
        return [b]

    def words(its):
        n = 0
        for it in its:
            ln = it.get('line') if isinstance(it, dict) and 'line' in it else (it[1] if isinstance(it, (list, tuple)) and len(it) > 1 else it)
            n += max(words_of(T(ln, 'en')), words_of(T(ln, 'zh'))) if isinstance(ln, dict) else words_of(str(ln or ''))
        return n + 2
    t = b.get('t') if isinstance(b.get('t'), (int, float)) else None
    ws = [words(g[1]) for g in groups]
    parts, do_rest = [], b.get('do')
    for k, (sp, its) in enumerate(groups):
        nb = dict(b)
        nb['say'] = list(its)
        nb['who'] = sp
        other = groups[k - 1][0] if k else (groups[1][0] if b.get('who') == sp else b.get('who'))
        nb['with'] = b.get('with') if (k == 0 and b.get('who') == sp and b.get('with')) else other
        nb.pop('say_t', None)
        if k + 1 < len(groups):
            nxt = groups[k + 1][1][0]
            tc = nxt.get('t', nxt.get('at')) if isinstance(nxt, dict) else None
            if isinstance(tc, (int, float)):
                head, do_rest = _do_split(do_rest, float(tc))
                nb['do'] = head if canon(head) else do_rest
                if not canon(head):
                    do_rest = None
            else:
                nb['do'] = do_rest
                do_rest = None
        else:
            nb['do'] = do_rest
        if not canon(nb.get('do')):
            nb['do'] = {lg: fill(T(lib()['v401']['split']['line_do'], lg), who=sp) for lg in ('en', 'zh')}
        if k:
            for key in ACT_KEYS:
                nb.pop(key, None)
            nb['_part'] = k
            nb['_lsplit'] = True
            nb['force'] = {}
        nb['_split'] = True
        if t is not None:
            nb['t'] = max(1.0, t * ws[k] / float(sum(ws)))
        parts.append(nb)
    return parts


def split_emerge(sc, b, want):
    """a beat that opens on an emergence and speaks later, when no set-up shows the source of the
    emergence and sees the speaker, gets a wordless emergence shot before it: the beat's own words up to its first timed
    event, the emerging person as its subject, the seconds up to the line."""
    t = b.get('t') if isinstance(b.get('t'), (int, float)) else None
    frac = float(want.get('frac') or 0.4)
    head, _ = _do_split(b.get('do'), -1.0)
    who = want.get('who') or b.get('who')
    nb = {'type': 'establish', 'who': who, 'with': b.get('who') if b.get('who') != who else b.get('with'),
          'do': head if canon(head) else b.get('do'), '_emerge_shot': True, '_auto': True, '_split': True,
          '_src': b['_src'], '_part': 1, '_n': b['_n'], 'cut': 'hard', 'thing': b.get('thing')}
    if t is not None:
        take = max(1.5, min(t - 1.5, t * frac))
        nb['t'] = take
        b = dict(b, t=t - take)
    return [nb, b]


def split_needs(sc, beats):
    """the beats the first pass cannot shoot with every speaker seen: {src: {'kind': 'lines'}}
    when two speakers' lines share a shot that no set-up sees them both in (and each one alone is seen by some
    set-up); {src: {'kind': 'emerge', 'frac', 'who'}} when a shot opens on an emergence and holds a line, and no set-up
    both shows the emergence's source and sees the speaker."""
    need = {}
    blk = sc.blk
    if sc.mode != 'scene' or not blk or sc.spec.get('_splits'):
        return need
    for b in beats:
        if b.get('opener_shot') or b.part or b.get('_auto'):
            continue
        req = req_speakers(sc, b)
        if not req:
            continue
        keys = [b.force['setup']] if b.force.get('setup') in sc.setups else sc.setup_keys
        ok_all = [k for k in keys if speakers_seen(sc, b, k, req)]
        if len(req) >= 2 and not ok_all and len(set(l[0] for l in b.lines)) >= 2 and isinstance(b.get('say'), list):
            if all(any(speakers_seen(sc, b, k, [x]) for k in keys) for x in req) and float(b.te) - float(b.ts) >= 3:
                need[str(b.src)] = {'kind': 'lines'}
                continue
        ems = [(tag, em) for tag, em in blk.emergences(b.ts, b.te) if em['t'] < float(b.ts) + 1.0]
        if ems and ok_all and b.windows:
            hf = max(BK.hfov_for(x, sc.aspect) for x in lib()['sizes']['full']['views'])
            if not any(all(blk.shows_source(k, em, hf) for _, em in ems) for k in ok_all):
                a = float(b.windows[0][0])
                if a - float(b.ts) >= 1.5 and float(b.te) - a >= 1.5:
                    need[str(b.src)] = {'kind': 'emerge', 'frac': round((a - float(b.ts)) / (float(b.te) - float(b.ts)), 3),
                                        'who': ems[0][0]}
    return need


def has_onscreen_line(b):
    """A raw beat speaks on screen: a `say` that is not a voice-over only."""
    say = b.get('say')
    if not say:
        return False
    items = say if isinstance(say, list) else [say]
    for it in items:
        vo = it.get('vo', b.get('vo')) if isinstance(it, dict) and 'line' in it else b.get('vo')
        if vo is not True:
            return True
    return False


def opener_plan(sc, raw):
    """'insert' (a 0.5 s wide opener before beat 1) for every generation in scene mode with people: the
    first of a scene, a change of place and a continuation alike; None only for `opener: false` (spec or blocking), the
    pass and face modes, and a scene with nobody in it."""
    spec = sc.spec
    sb = spec.get('blocking') if isinstance(spec.get('blocking'), dict) else {}
    if getattr(sc, 'mode', 'scene') != 'scene' or not raw or sc.nobody:
        return None
    if spec.get('opener') is False or sb.get('opener') is False:
        return None
    asked = spec.get('opener') is True or isinstance(spec.get('opener'), dict) or sb.get('opener') is True \
        or isinstance(sb.get('opener'), dict)
    if not asked and not opener_default():
        return None     # 2.0: the first story shot starts at 0 s; `opener: true` asks for the service opener
    return 'insert'


def opener_do(sc, first):
    """The action of an inserted opener: the first beat's own words up to their first timed event (what everyone is
    already doing when the clip cuts in), else the lib's neutral line."""
    def clip(t):
        if not isinstance(t, str) or not t.strip():
            return ''
        ins = instants(t)
        head = t[:ins[0][1]] if ins else t
        head = re.sub(r'(?:\b(?:and\s+)?(?:at|from|by|until)\s*|第\s*)$', '', head.rstrip())
        head = re.split(r'[;；。]|\.(?:\s|$)', head)[0]
        return head.strip(' ,，;；:：')
    do = first.get('do')
    out = {k: clip(v) for k, v in do.items() if k in ('en', 'zh')} if isinstance(do, dict) else clip(do)
    if not canon(out) or (isinstance(out, dict) and not all(out.get(k) for k in ('en', 'zh') if k in do)):
        out = {k: v for k, v in lib()['v40_int']['opener_do'].items() if k in ('en', 'zh')}
    return out


def shot_room(sc, raw, dur):
    """how many shots of 2 s or more the clip holds once the lines have their windows at a quick pace."""
    fast = lib()['delivery']['rates']['fast']
    used, wordless = 0, 0
    for b in raw:
        say = b.get('say')
        items = [say] if isinstance(say, (str, dict)) and not (isinstance(say, dict) and 'line' not in say and not set(say) & {'en', 'zh'}) else \
            (say if isinstance(say, list) else [])
        ws = []
        for it in items:
            line = it.get('line') if isinstance(it, dict) and 'line' in it else (it[1] if isinstance(it, (list, tuple)) and len(it) > 1 else it)
            if isinstance(line, dict):
                w = max(words_of(T(line, 'en')), words_of(T(line, 'zh')))
            elif isinstance(line, str) and line.strip():
                w = words_of(line)
            else:
                continue
            ws.append(max(1, int(math.ceil(w / fast - 1e-9))))
        if ws:
            used += sum(ws) + len(ws)
        else:
            wordless += 1
    hook_min = lib()['v353']['cut']['hook_min']
    free = dur - used - wordless * hook_min
    return len(raw) + max(0, int(free // hook_min))


V_SKIP = {'and', 'then', 'also', 'still', 'just', 'now', 'suddenly', 'again', 'finally', 'instantly', 'immediately',
          'both', 'all', 'to', 'starts', 'begins', 'tries', 'only', 'even', 'already', 'nearly', 'almost', 'never'}
V_PRON = {'he', 'she', 'they', 'i', 'we', 'who', 'you'}
V_AFTER_HER = {'into', 'across', 'against', 'to', 'back', 'away', 'off', 'down', 'hard', 'again', 'with', 'in', 'on',
               'onto', 'over', 'aside', 'out', 'up', 'once', 'twice', 'and', 'then', 'as', 'at', 'from', 'flat', 'clean'}


def person_verb(sc, who, rx, text, animals=False):
    """is a match of rx in text a verb whose subject is someone of the scene? The subject is the word just
    before the verb (adverbs and 'and' skipped): a pronoun, a tag, a name or a label of the cast; or nothing at all, when
    the clause opens on the verb and the beat's own person acts. 'her' followed by a noun is a possessive ('throws her
    head back'), not the one hit."""
    if not text:
        return False
    present = [p for p in dict.fromkeys([who] + list(sc.cast) + list(sc.extras))
               if p and p in sc.people and (animals or not sc.is_animal(p))]
    names = []
    for p in present:
        names.append(p.lower())
        for k in ('name', 'tag'):
            for lg in ('en', 'zh'):
                n = T(sc.P(p).get(k), lg)
                if n:
                    names.append(n.lower())

    def person_at_end(words):
        tail = ' '.join(words).lower()
        if words and words[-1].lower() in V_PRON:
            return True
        return any(n and (tail == n or tail.endswith(' ' + n) or tail.endswith(n) and n.startswith('@')) for n in names)
    for clause in re.split(r'[,;.:!?，；。：！？]|\bwhile\b|\bwhen\b|\bas\b', text):
        for m in rx.finditer(clause):
            before = clause[:m.start()]
            if RX['han'].search(m.group(0)):
                zh_refs = person_refs(sc, before, present) or re.search(r'[他她]', before)
                if not before.strip() or zh_refs:
                    return True
                continue
            if m.group(0).lower().endswith(' her'):
                nxt = re.match(r"\s*([A-Za-z']+)", clause[m.end():])
                if nxt and nxt.group(1).lower() not in V_AFTER_HER:
                    continue   # a possessive: "throws her head back"
            toks = re.findall(r"[@\w'’-]+", before)
            j = len(toks) - 1
            while j >= 0 and (toks[j].lower() in V_SKIP or toks[j].lower().endswith('ly')):
                j -= 1
            if j < 0:
                return True     # the clause opens on the verb: the beat's own person acts
            if person_at_end(toks[max(0, j - 3):j + 1]):
                return True
            # a coordinated verb: "she turns and runs"
            if j >= 1 and re.match(r"[a-z]+(?:s|ed)$", toks[j].lower()) and toks[j].lower() not in ('his', 'its', 'this', 'was', 'has', 'is') \
                    and person_at_end(toks[max(0, j - 4):j]):
                return True
    return False


STILL_EN = re.compile(r"\b(?:sits?|sitting|seated|sat|stands? still|motionless|does not move|doesn't move|lies? still|lying still"
                      r"|frozen in place|without moving)\b", re.I)
STILL_ZH = re.compile(r'坐着|坐在|坐下|一动不动|站着不动|躺着不动')


def act_seconds(b):
    """([seconds of the timed acting items], [the key-like ones: the turn, and the act of a peak]) of a raw beat."""
    acts, keys = [], []
    for k in ('by', 'leak', 'lands'):
        v = b.get(k)
        if isinstance(v, dict) and v.get('who') is not None:
            v = v.get('text') if v.get('text') else {x: y for x, y in v.items() if x in ('en', 'zh')}
        t = AC.act_time(canon(v) + ' ' + T(v, 'zh')) if v else None
        if t is not None:
            acts.append(float(t))
            if k == 'by' and b.get('peak'):
                keys.append(float(t))
    tn = b.get('turn')
    if isinstance(tn, dict):
        t = tn.get('t')
        if not (isinstance(t, (int, float)) and not isinstance(t, bool)):
            t = AC.act_time(canon(tn.get('by')) + ' ' + T(tn.get('by'), 'zh')) if tn.get('by') else None
        if t is not None:
            acts.append(float(t))
            keys.append(float(t))
    return sorted(set(acts)), sorted(set(keys))


def approacher(sc, b, do_c, do_z):
    """the person who steps in, by the beat's own approach verb (steps in, closes in, advances, 逼近, 上前):
    the person the clause names before the verb, else the beat's own person when the clause opens on it; None when no
    one of the scene steps in."""
    present = [p for p in dict.fromkeys([b.who] + list(sc.cast) + list(sc.extras))
               if p and p in sc.people and not sc.is_animal(p)]
    for text in (do_c or '', do_z or ''):
        if not text:
            continue
        for clause in re.split(r'[,;.:!?，；。：！？]|\bwhile\b|\bwhen\b|\bas\b', text):
            m = RX['approach'].search(clause)
            if not m:
                continue
            refs = person_refs(sc, clause[:m.start()], present)
            if refs:
                return refs[-1][1]
            before = clause[:m.start()].strip()
            if not before or re.fullmatch(r"(?:(?:and|then|now|slowly|suddenly|finally|at \d+(?:\.\d+)?\s*s)\s*)+", before, re.I) \
                    or re.fullmatch(r'(?:\d+(?:\.\d+)?秒时?)?', before):
                return b.who if b.who in present else None
    return None


def line_is_vo(sc, flag, how, i):
    """a voice-over line: `vo: true` on the say item (or the beat); a delivery that names a voice-over is read
    as one too, with a NOTE."""
    if flag is True:
        return True
    h = canon(how) + ' ' + (T(how, 'zh') if isinstance(how, dict) else '')
    if flag is None and h.strip() and re.search(lib()['v40_auto']['vo']['rx'], h, re.I):
        sc.fixes.append(('beat %d say' % (i + 1), 'F-VO', 'how: ' + canon(how), lib()['v40_auto']['vo']['note']))
        return True
    return False


def onscreen_speakers(b, unique=True):
    """the people whose lines are spoken on screen (a voice-over is not)."""
    out = [l[0] for l, vo in zip(b.lines or [], (b.get('line_vo') or []) + [False] * len(b.lines or [])) if not vo and l[0]]
    return list(dict.fromkeys(out)) if unique else out


def vo_text(sc, kind, sp, line, how, a, e, lgw):
    """a voice-over line in a shot ('action'), in GOAL ('goal') or in SOUND ('sound')."""
    lang = sc.lang
    hw = canon(how) if lang == 'en' else T(how, 'zh')
    if how and re.search(lib()['v40_auto']['vo']['rx'], canon(how) + ' ' + T(how, 'zh'), re.I):
        hw = ''      # the delivery only said "voice-over": the template says it
    hw = ((', ' if lang == 'en' else '，') + hw) if hw else ''
    return fill(T(lib()['v40_auto']['vo'][kind], lang), a=a, b=e, who=sc.label(sp), line=line, lb='{', rb='}', lang=lgw, how=hw)


def vo_goal(sc, beats):
    out = ''
    for b in beats:
        for (sp, line, how), (a, e), vo in zip(b.lines, b.windows, b.line_vo or [False] * len(b.lines)):
            if vo:
                out += vo_text(sc, 'goal', sp, line, how, a, e, '')
    return out


def norm_beats(sc):
    """Each beat: type, who, with, thing, lines, needs (from the spec, inferred when missing)."""
    L = lib()
    raw = [b for b in (sc.spec.get('beats') or []) if isinstance(b, dict)]
    if sc.spec.get('quick') is not True:
        raw = split_beats(sc, raw)
    if not raw:
        sc.asks.append(('What happens in this scene: one line per beat?', 'one quiet beat of the first person'))
        raw = [{'type': 'alone' if len(sc.cast) < 2 else 'talk', 'do': ''}]
    beats = []
    for i, b in enumerate(raw):
        B = Obj(b)
        B.i = i
        # lines: a string, or {en, zh}; the window is timed on the longer of the two so both builds cut alike
        lines, wlen = [], []
        say = b.get('say')
        wh = 'beat %d say' % (i + 1)

        def line_text(x):
            return sc.T(x, wh).strip() if isinstance(x, (str, dict)) else str(x).strip()

        def line_len(x):
            if isinstance(x, dict):
                return max(words_of(T(x, 'en')), words_of(T(x, 'zh')))
            return words_of(line_text(x))

        def num(x):
            return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None
        lts = []   # the second each line starts, when the writer gives it
        vos = []   # a voice-over line (a say item with "vo": true)
        lraw = []  # speech v2: every reading of each line, for its window in syllables
        if isinstance(say, dict) and 'line' in say:
            say = [say]
        if isinstance(say, (str, dict)) and canon(say).strip():
            lraw.append(R6.line_readings(say))
            vos.append(line_is_vo(sc, b.get('vo'), b.get('how'), i))
            sp = b.get('who')
            if not sp:
                if len(sc.cast) > 1:
                    sc.asks.append(('Who says "%s" in beat %d?' % (canon(say).strip()[:60], i + 1),
                                    'the first in the cast, %s' % (sc.cast[0] if sc.cast else 'the subject')))
                sp = sc.cast[0] if sc.cast else None
            lines.append([sp, line_text(say), b.get('how')])
            wlen.append(line_len(say))
            lts.append(num(b.get('say_t')))
        elif isinstance(say, list):
            for it in say:
                if isinstance(it, dict) and 'line' in it:
                    lraw.append(R6.line_readings(it['line']))
                    vos.append(line_is_vo(sc, it.get('vo', b.get('vo')), it.get('how') or b.get('how'), i))
                    lines.append([it.get('who') or b.get('who') or (sc.cast[0] if sc.cast else None), line_text(it['line']),
                                  it.get('how') or b.get('how')])
                    wlen.append(line_len(it['line']))
                    lts.append(num(it.get('t', it.get('at'))))
                elif isinstance(it, (list, tuple)) and len(it) >= 2:
                    lraw.append(R6.line_readings(it[1]))
                    vos.append(line_is_vo(sc, b.get('vo'), it[2] if len(it) > 2 and it[2] else b.get('how'), i))
                    lines.append([it[0], line_text(it[1]), it[2] if len(it) > 2 and it[2] else b.get('how')])
                    wlen.append(line_len(it[1]))
                    lts.append(num(it[3]) if len(it) > 3 else None)
                elif isinstance(it, (str, dict)):
                    lraw.append(R6.line_readings(it))
                    vos.append(line_is_vo(sc, b.get('vo'), b.get('how'), i))
                    lines.append([b.get('who') or (sc.cast[0] if sc.cast else None), line_text(it), b.get('how')])
                    wlen.append(line_len(it))
                    lts.append(None)
            if len(lts) == 1 and lts[0] is None:
                lts[0] = num(b.get('say_t'))
        B.lines = lines
        B.wlen = wlen
        if R6.speech():
            B['_r6_lraw'] = lraw
        B.line_t = lts
        B.line_vo = (vos + [False] * len(lines))[:len(lines)]
        # a line the spec plays over its listener (`over`: "listener" or the listener's @tag, on the say
        # item or the beat): its speaker may be off frame, the listener is the subject
        ovs = []
        items_ = say if isinstance(say, list) else ([say] if say else [])
        for it in items_:
            ov = it.get('over') if isinstance(it, dict) and 'line' in it else None
            ovs.append(ov if ov is not None else b.get('over'))
        B.line_over = [bool(x) for x in (ovs + [None] * len(lines))[:len(lines)]]
        # each line's own speaker as written (the line's who, else the beat's who), None when
        # nothing names one (acting.resolve_roles then asks; the engine's cast[0] stays only for rendering)
        raw_sp = []
        if isinstance(say, (str, dict)) and not (isinstance(say, dict) and 'line' in say) and canon(say).strip():
            raw_sp.append(b.get('who') if isinstance(b.get('who'), str) else None)
        elif isinstance(say, list):
            for it in say:
                if isinstance(it, dict) and 'line' in it:
                    raw_sp.append(it.get('who') or b.get('who') or None)
                elif isinstance(it, (list, tuple)) and len(it) >= 2:
                    raw_sp.append(it[0] if isinstance(it[0], str) else None)
                elif isinstance(it, (str, dict)):
                    raw_sp.append(b.get('who') if isinstance(b.get('who'), str) else None)
        B.line_raw = (raw_sp + [None] * len(lines))[:len(lines)]
        # the acting seconds (by, leak, lands, turn) sit inside their shot like the do's events;
        # the turn (and the act of a peak) keeps the key event's 1.5 s before its cut
        B.acts, B.akeys = act_seconds(b)
        # do: the build language for the words, one canonical reading for every choice
        do = sc.T(b.get('do'), 'beat %d do' % (i + 1)) or ''
        do_c = canon(b.get('do'))
        B.do_c = do_c
        if not do and not lines and not sc.nobody:
            sc.asks.append(('What happens in beat %d?' % (i + 1), 'the subject listens, still inside the moment'))
        # who and with
        who = b.get('who') or (lines[0][0] if lines else None) or (sc.cast[0] if sc.cast else None)
        if not who and sc.nobody and not lines:
            who = None      # a scene with no people: the place and its things, no QUESTION, no @someone
        elif not who:
            sc.asks.append(('Who is in this scene?', 'one person'))
            who = '@someone'
            sc.cast.append(who)
            sc.people.setdefault(who, {})
            sc.order.append(who)
            sc.pos[who] = len(sc.order) - 1
        if who is not None and who not in sc.people:
            sc.asks.append(('Is %s in this scene? It is not in the cast.' % who, 'added to the cast'))
            sc.people[who] = {}
            sc.cast.append(who)
            sc.order.append(who)
            sc.pos[who] = len(sc.order) - 1
        B.who = who
        # the writer's own who and with, before any fallback (blocking and acting read them)
        B.raw_who = b.get('who') if isinstance(b.get('who'), str) else None
        B.raw_with = b.get('with') if isinstance(b.get('with'), str) else None
        B.type_given = b.get('type') in L['beats'] and b.get('type') != 'status'
        partner = b.get('with')
        if not partner and who is not None:
            others = [c for c in sc.cast if c != who]
            spk = [l[0] for l in lines if l[0] and l[0] != who]
            prevw = beats[-1].who if beats and beats[-1].who != who else None
            partner = (spk[0] if spk else None) or (prevw if prevw in others else None) or (others[0] if others else None)
        # F-SEEN is a CHECK only (the auto-reframe pushed the dialogue into frontal, centred frames,
        # composition 1.25); a beat whose only line is its partner's keeps its own who, and seen_check reports it
        B['with'] = partner
        # type (the canonical do: both builds infer the same; an animal's head toss is not a blow)
        t = 'hold' if b.get('hold') else b.get('type')
        animal = sc.is_animal(who)
        # a blow or a run is inferred only from a verb whose subject is someone of the scene ("she runs",
        # "he punches"), never from a noun or another subject ("sweat running", "foam runs in", "a hit song")
        hit_rx = (not animal) and who is not None and person_verb(sc, who, RX['hit'], do_c)
        run_rx = who is not None and person_verb(sc, who, RX['run'], do_c, animals=True)
        if t not in L['beats'] or t == 'status':
            if t:
                sc.tips.append('beat %d: type "%s" is not one of the 15; inferred instead.' % (i + 1, t))
            if hit_rx:
                t = 'hit'
            elif run_rx:
                t = 'chase'
            elif RX['handover'].search(do_c):
                t = 'handover'
            elif RX['walk'].search(do_c):
                t = 'walk_talk'
            elif lines:
                t = 'talk'
            elif who is None:
                t = 'detail' if b.get('thing') else 'establish'
            else:
                t = 'alone' if not partner else 'listen'
        B.type = t
        # thing
        th = b.get('thing')
        B.thing_key = th if isinstance(th, str) and th in sc.things else None
        B.thing = sc.label(th) if B.thing_key else (sc.T(th, 'beat %d thing' % (i + 1)) if th else '')
        B.thing_c = th if isinstance(th, str) else canon(th)
        # the key event's clause starts on its main verb; a preparation goes to its own earlier event
        B.evs = [x[0] for x in instants(do_c)]
        key = beat_key(sc, B)
        if key is not None and (b.get('peak') or b.get('key') is True):
            # F-PEAK only for a beat marked peak or key: true (a numeric key keeps its cut margin, no check)
            peak_fix(sc, B, key, i)
            do_c = B.do_c
        B.key = key
        do_z = T(B.get('do'), 'zh') if isinstance(B.get('do'), dict) else (do_c if RX['han'].search(do_c) else '')
        B.do_z = do_z
        B.gz = gaze_parse(T(B.get('do'), 'en') if isinstance(B.get('do'), dict) else do_c, do_z)
        # needs
        n = set()
        if t == 'walk_talk' or RX['walk'].search(do_c):
            n.add('walk')
        if t == 'chase' or run_rx:
            n.update(('run', 'walk'))
        # 2.0.2: a blow verb in `do` makes a blow only on a beat typed hit or a beat with no type; a beat the writer typed
        # otherwise (a slap on the arm in a talk beat at a dinner) prints its `do` as written, with no fight lines,
        # no fight camera and no fight physics
        if hit_rx and B.type_given and t != 'hit':
            sc.tips.append('beat %d: `do` names a blow on a %s beat: printed as written, with no fight lines or physics '
                           '(type the beat hit for a blow with its contact and physics)' % (i + 1, t))
            hit_rx = False
        B.blow_on = None
        if t == 'hit' or hit_rx:
            n.add('hit')
            B.blow_on = blow_target(sc, B)
            # a grab, a hold or a struggle without a blow verb in the beat's own acts (do, by, turn.by) is weight, not
            # a fight: no strike is invented, the writer's act prints as written with the grip and struggle physics
            if grab_only(b, do_c, do_z):
                n.discard('hit')
                n.add('grab')
                if t == 'hit':
                    B.type = 'confront'
                    sc.fixes.append(('beat %d type' % (i + 1), 'F-GRAB', 'hit', 'confront: a grab or a struggle with no blow '
                                     'in do, by or turn.by prints as written, with its grip and pull'))
        # a step in only from an approach verb whose subject is someone of the scene, and the one who steps
        # in is that verb's subject ("the frame is pushed back as @teo steps in" for a seated @teo was the bug)
        B.approacher = approacher(sc, B, do_c, do_z)
        if B.approacher:
            n.add('approach')
        B.still = bool(STILL_EN.search(do_c or '') or STILL_ZH.search(do_z or ''))   # B02: a seated beat takes no participant move
        if RX['turn'].search(do_c):
            n.add('turn')
        if B.thing:
            n.add('thing')
            if B.thing_key or RX['lift'].search(do_c) or t == 'handover':
                n.add('prop')
        tm = RX['time_' + ('zh' if RX['han'].search(do_c) else 'en')].search(do_c)
        B.event_t = float(tm.group(1)) if tm else None
        if B.event_t is not None or lines or B.thing:
            n.add('event')
        if partner:
            n.add('near')
            if t in ('intimate', 'talk', 'confront', 'comic', 'listen', 'walk_talk'):
                n.add('pair')
            if t in ('talk', 'walk_talk', 'confront', 'intimate') or any(l[0] == partner for l in lines):
                n.add('near_active')
        if t == 'crowd' or sc.place.get('crowd') or RX['crowd'].search(do_c):
            n.add('crowd')
        if not any(l[0] == who for l, vo in zip(lines, B.line_vo) if not vo):
            n.add('silent')
        B.needs = n
        # 2.4.2: a fight shot (fight_shot) keeps the key event 1.0 s before its cut (the peak 1.5 s), and its look before
        # the blow (`by` at or before the do's first event: the fight card's `read`) only 0.3 s after its cut; that look
        # is no key event of the peak for the cut margins (cut_akeys)
        if fight_shot(sc, B):
            B['_fight'] = True
            bv = b.get('by')
            if isinstance(bv, dict) and bv.get('who') is not None:
                bv = bv.get('text') if bv.get('text') else {x: y for x, y in bv.items() if x in ('en', 'zh')}
            bt = AC.act_time(canon(bv) + ' ' + T(bv, 'zh')) if bv else None
            if bt is not None and (not B.evs or float(bt) <= min(B.evs) + 1e-6) and act_side(canon(bv), T(bv, 'zh')) == 'face':
                B['_lead'] = [float(bt)]    # a look (eyes, a glance), never the act itself
        # 3.5.3 F-SEEN and the cues: what the beat's own words ask the frame to hold
        B.hands, B.hands_who = hands_thing(sc, B, given=b.get('who'))
        B.look_thing = shared_look(sc, B)
        B.gaze = bool(RX['gaze_en'].search(do_c) or RX['gaze_zh'].search(do_z) or RX['phone_en'].search(do_c)
                      or RX['phone_zh'].search(do_z))
        B.auto = bool(b.get('_auto'))
        B.opener_shot = bool(b.get('_opener_shot'))
        B.force = dict(b.get('force') or {})
        # 2.4.2: `force.on` ("@tag"): whose face the shot frames (frame_pair), at any size; else in a fight shot a blow
        # at chest, close or tight frames the one it lands on (`_hit_on`: the blow's target, contact.on, `to`, `with`)
        fo = B.force.get('on')
        if fo is not None:
            if isinstance(fo, str) and fo in sc.people and (fo in sc.cast or fo in (sc.extras or ())):
                B['_on'] = fo
            elif 'F-FORCE' not in sc.keep:
                msg = ('force.on "%s" is not a person of this scene, so the shot frames %s as before; give one of %s'
                       % (fo, B.who or 'the beat\'s own person', ', '.join(p for p in dict.fromkeys(list(sc.cast) + list(sc.extras or ()))
                                                                          if isinstance(p, str))))
                if ('shot %d' % (i + 1), 'F-FORCE', msg) not in sc.checks:
                    sc.checks.append(('shot %d' % (i + 1), 'F-FORCE', msg))
        elif B.get('_fight') and B.type == 'hit' and 'hit' in (B.needs or ()):
            con_ = b.get('contact') if isinstance(b.get('contact'), dict) else {}
            for r in (B.blow_on, con_.get('on'), b.get('to'), b.get('with')):
                if isinstance(r, str) and r in sc.people and r != B.who:
                    B['_hit_on'] = r
                    break
        B.src = b.get('_src', i)
        B.part = b.get('_part', 0)
        B.cut = b.get('cut') or 'hard'
        B.roll = b.get('roll', 0)
        beats.append(B)
    return beats


# ---------------------------------------------------------------- timing

def _allocate(sc, beats, relax_hold, fx):
    """The whole-second shot lengths: the asked lengths, room for the lines, the hook floor of 2 s and the
    hold's 6 s (unless relaxed). Returns (dur, lengths, rate, minimum lengths, the reason for the length, user dur)."""
    L = lib()
    rates = L['delivery']['rates']
    n = len(beats)
    if n > 1 and beats[0].get('opener_shot'):
        # the opener lasts exactly 0.5 s and is exempt from the shot minimums (the 2 s hook floor, a
        # beat's own minimum): the beats share the clip in whole seconds as if it were not there, and the opener is carved
        # out of the first beat's shot, so the cuts after it stay whole seconds (0.5, 3, 6 ...)
        od = float(L['v403']['opener']['t'])      # 1 s
        dur, Ls, rate, mins, reason, user_dur, windows = _allocate(sc, beats[1:], relax_hold, fx)
        Ls, mins = list(Ls), list(mins)
        if Ls[0] - od < max(1.0, mins[0]) - 1e-6:
            donors = [j for j in range(1, len(Ls)) if Ls[j] > mins[j]]
            if donors:
                j = min(donors, key=lambda j: (j, bool(beats[j + 1].lines)))
                Ls[j] -= 1
                Ls[0] += 1
        first = Ls[0] - od
        return dur, [od, first] + Ls[1:], rate, [0, min(mins[0], first)] + mins[1:], reason, user_dur, windows
    raw = []
    for b in beats:
        t = b.get('t')
        raw.append(float(t) if isinstance(t, (int, float)) and t > 0 else None)
    if any(r is None for r in raw):
        known = [r for r in raw if r]
        fill_v = (sum(known) / len(known)) if known else 1.0
        raw = [r if r else fill_v for r in raw]
    total = sum(raw)
    dur = sc.spec.get('dur')
    user_dur = isinstance(dur, (int, float)) and dur > 0
    reason = ''
    if user_dur:
        dur = int(round(dur))
    elif all(isinstance(b.get('t'), (int, float)) for b in beats):
        dur = int(round(total))
        if dur < 4:
            dur = 4
        if dur > 30:
            dur = 30
    else:
        orig = [x for x in (sc.spec.get('beats') or []) if isinstance(x, dict)]
        dur = int(guess_dur(sc.spec, orig))
        reason = '15 s: a hard beat (hook or reveal)' if dur == 15 else '30 s: a connected scene'
    hook = sc.spec.get('role') == 'hook' or bool(sc.spec.get('hook'))
    hook_min = L['v353']['cut']['hook_min']

    def windows(b, rate):
        ws = []
        wl = b.get('wlen') or []
        for k, (sp, line, how) in enumerate(b.lines):
            w = wl[k] if k < len(wl) else words_of(line)
            ws.append(max(1, int(math.ceil(w / rate - 1e-9))))
        return ws

    def needs(rate):
        out = []
        for i, b in enumerate(beats):
            ws = windows(b, rate)
            need = (sum(ws) + (len(ws) - 1) + (2 if i == n - 1 else 1)) if ws else 2
            mt = L['beats'][b.type].get('min_t', 2)
            if b.type == 'hold' and relax_hold:
                mt = max(2, int(round(raw[i])))
            need = max(need, mt)
            fast = sc.spec.get('role') == 'cliffhanger' and not ws
            m = max(1 if fast else 2, need if ws or b.type == 'hold' else (1 if fast else need))
            if hook:
                m = max(m, hook_min)    # a hook shot lasts 2 s or more
            if b.get('_pmin') is not None and not ws:
                m = min(m, b.get('_pmin'))    # 2.4.0 (C): a wordless part of a density cut (1.5 s in action)
            out.append(m)
        return out

    def allocate(mins, dur):
        """Whole-second cuts near the asked ones (cumulative rounding), then room for the lines,
        taken from the nearest shots that have it."""
        if sum(mins) > dur:
            return list(mins), dur - sum(mins)
        want = [r * dur / total for r in raw]
        ends, cum = [], 0.0
        for k_, w in enumerate(want):
            cum += w
            if beats[k_].get('_tail_s') is not None:
                ends.append(math.floor(cum * 2 + 0.5) / 2.0)     # 2.4.0 (C): a density cut sits on a half second
            else:
                ends.append(int(math.floor(cum + 0.5)))
        ends[-1] = dur
        Ls = [ends[0]] + [ends[k] - ends[k - 1] for k in range(1, n)]
        for k in range(n):
            while Ls[k] < mins[k]:
                donors = [j for j in range(n) if j != k and Ls[j] > mins[j]]
                if not donors:
                    break
                j = min(donors, key=lambda j: (abs(j - k), bool(beats[j].lines), j))
                Ls[j] -= 1
                Ls[k] += 1
        return Ls, 0

    rate = rates['normal']
    mins = needs(rate)
    Ls, diff = allocate(mins, dur)
    if diff < 0 and not user_dur and dur < 30:
        old = dur
        dur = min(30, max(dur, sum(mins)))
        fx.append(('FORMAT', 'F-TIMING', '%d s' % old, '%d s (the lines need %d s)' % (dur, sum(mins))))
        Ls, diff = allocate(mins, dur)
    if diff < 0:
        rate = rates['fast']
        mins = needs(rate)
        Ls, diff = allocate(mins, dur)
        fx.append(('FORMAT', 'F-TIMING', 'the lines at a normal pace', 'the lines at a quick pace to fit %d s' % dur))
    if diff < 0:
        line_need = sum(m for m, b in zip(mins, beats) if b.lines)
        mins = [m if b.lines else 1 for m, b in zip(mins, beats)]
        Ls, diff = allocate(mins, dur)
        if hook and any(l < hook_min for l in Ls):
            # 4.0 B24 (u1: "merge beats to 7 shots or fewer" for 7 shots, while the lines squeezed five shots to 1 s): two
            # checks, each satisfiable by its own advice
            if n > dur // hook_min:
                fx.append(('FORMAT', 'CHECK:F-SHOTS', '%d shots in a %d s hook' % (n, dur),
                           'too many shots: a hook shot lasts 2 s or more (1-s shots repeat an action and leave an '
                           'empty insert); merge beats to %d shots or fewer' % (dur // hook_min)))
            else:
                wl = [k + 1 for k, b in enumerate(beats) if b.lines]
                n_wordless = n - len(wl)
                fx.append(('FORMAT', 'CHECK:F-SHOTS', 'the lines need %d s of this %d s hook' % (line_need, dur),
                           'the lines of shots %s need %d s at a quick pace and the %d other shots need %d s each, %d s in all: '
                           'cut words, split the clip, or raise dur to %d s' % (', '.join(map(str, wl)), line_need, n_wordless,
                                                                               hook_min, line_need + n_wordless * hook_min,
                                                                               line_need + n_wordless * hook_min)))
    if diff < 0:
        old = dur
        dur = sum(Ls)
        fx.append(('FORMAT', 'F-TIMING', '%d s' % old, '%d s: the lines cannot fit a shorter clip' % dur))
    want = [r * dur / total for r in raw]
    changed = [k + 1 for k in range(n) if abs(Ls[k] - want[k]) >= 1.0]
    if changed and abs(total - dur) < 0.6:
        fx.append(('FORMAT', 'F-TIMING', 'shot lengths %s' % ', '.join(fmt_t(w) for w in want),
                   'whole seconds %s (shots %s moved a second or more to give the lines room)'
                   % (', '.join(str(x) for x in Ls), ', '.join(str(c) for c in changed))))
    elif abs(total - dur) >= 0.6 and all(isinstance(b.get('t'), (int, float)) for b in beats):
        fx.append(('FORMAT', 'F-TIMING', 'beats sum to %s s' % fmt_t(total), 'scaled to %d s' % dur))
    return dur, Ls, rate, [min(m, l) for m, l in zip(mins, Ls)], reason, user_dur, windows


def own_windows(b, ws):
    """The line windows that start at their own second (say_t, a fourth item, or a speech verb at an instant)."""
    return [(b.line_t[k], b.line_t[k] + w) for k, w in enumerate(ws) if k < len(b.line_t or []) and b.line_t[k] is not None]


def cut_margins(sc, beats, mins, ws_all, apply=True):
    """every event of a beat sits at least 1 s inside its own shot, the key event at least
    1.5 s before its cut. The cuts move in whole seconds; an event that no cut can serve moves with its beat's other
    events inside the shot (F-CUT), and what still cannot fit is a CHECK. Returns the number of events the cuts could
    not serve."""
    C = lib()['v353']['cut']

    def _et(b):
        # 2.4.0 (C): the parts of a density cut keep its own margins (LAYOUT_M), the engine's other cuts 1.0 / 1.5 / 1.0 s
        return b.get('_tail_s') if b.get('_tail_s') is not None else C['event_tail']

    def _kt(b):
        # 2.4.2: a fight shot 1.0 s, its peak 1.5 s (cut_key_tail)
        return cut_key_tail(b, C)

    def _eh(b):
        return b.get('_head_s') if b.get('_head_s') is not None else C['event_head']

    def _ah(b, t):
        # 2.4.2: the head margin of one instant (a fight shot's look before the blow 0.3 s; cut_head)
        return cut_head(b, t, C)

    def _heads(b):
        # 2.4.2: (instant, its head margin) of the beat's events and acts
        return [(t, _eh(b)) for t in (b.evs or [])] + [(t, _ah(b, t)) for t in (b.acts or [])]
    n = len(beats)
    # the 0.5 s opener's cut never moves, and the first beat after it takes no head margin (its events
    # only have to start after the opener)
    op = 1 if (n > 1 and beats[0].get('opener_shot')) else 0
    c = [0] + [b.te for b in beats]
    orig = list(c)
    eps = 1e-6

    def lo_of(k):
        b = beats[k]
        R = [(c[k] + mins[k], 'shot %d keeps %d s' % (k + 1, mins[k]))]
        if b.evs:
            R.append((max(b.evs) + _et(b), 'the event at %s s keeps %s s before its cut' % (fmt_t(max(b.evs)), fmt_t(_et(b)))))
        if b.key is not None:
            R.append((b.key + _kt(b), 'the key event at %s s keeps %s s before its cut' % (fmt_t(b.key), fmt_t(_kt(b)))))
        if b.acts:
            R.append((max(b.acts) + _et(b), 'the act at %s s keeps %s s before its cut' % (fmt_t(max(b.acts)), fmt_t(_et(b)))))
        for kt in cut_akeys(b):
            R.append((kt + _kt(b), 'the turn at %s s keeps %s s before its cut' % (fmt_t(kt), fmt_t(_kt(b)))))
        for a, e in own_windows(b, ws_all[k]):
            R.append((e, 'the line at %s s ends inside shot %d' % (fmt_t(a), k + 1)))
        v, why = max(R, key=lambda r: r[0])
        g = _gk(k)
        return _gr(math.ceil(v / g - eps) * g, g), why

    def hi_of(k):
        nb = beats[k + 1]
        R = [(c[k + 2] - mins[k + 1], 'shot %d keeps %d s' % (k + 2, mins[k + 1]))]
        if nb.evs:
            R.append((min(nb.evs) - _eh(nb), 'the event at %s s sits %s s inside shot %d' % (fmt_t(min(nb.evs)), fmt_t(_eh(nb)), k + 2)))
        if nb.acts:
            ta = min(nb.acts, key=lambda t: t - _ah(nb, t))
            R.append((ta - _ah(nb, ta), 'the act at %s s sits %s s inside shot %d' % (fmt_t(ta), fmt_t(_ah(nb, ta)), k + 2)))
        if nb.get('_head_k') is not None and nb.key is not None:
            R.append((nb.key - nb.get('_head_k'), 'the key event at %s s sits %s s inside shot %d' % (fmt_t(nb.key), fmt_t(nb.get('_head_k')), k + 2)))
        for a, e in own_windows(nb, ws_all[k + 1]):
            R.append((a, 'the line at %s s opens inside shot %d' % (fmt_t(a), k + 2)))
        v, why = min(R, key=lambda r: r[0])
        g = _gk(k)
        return _gr(math.floor(v / g + eps) * g, g), why

    def _gr(x, g=None):
        g = G_[0] if g is None else g
        return int(round(x)) if g >= 1 else round(x, 1)

    def _gk(k):
        # 2.4.0 (C): the cut after the part before a density cut moves on half seconds
        return min(G_[0], LAYOUT_M['grid']) if beats[k].get('_tail_s') is not None else G_[0]

    # the cuts move in whole seconds; when whole seconds leave an event stuck that tenths can serve, the
    # cuts are solved again in tenths (the act at 19.5 s and the insert's key event at 21.4 s share a cut at 20.4 s): never
    # a false F-CUT CHECK from rounding
    G_ = [1]
    why = {}

    def solve():
        if 'F-CUT' not in sc.keep:
            for _ in range(3 * n + 3):
                moved = False
                for k in range(op, n - 1):
                    (lo, wl), (hi, wh) = lo_of(k), hi_of(k)
                    cur = c[k + 1]
                    if lo > hi:
                        # a shot's own length is what blocks: the neighbouring cut gives way when it can (the chain)
                        if wl.startswith('shot %d keeps' % (k + 1)) and k >= 1 + op:
                            lo2, _ = lo_of(k - 1)
                            room = c[k] - max(lo2, 1)
                            give = min(room, lo - hi)
                            if give > 0:
                                c[k] -= give
                                why[k - 1] = 'room for the events of shot %d' % (k + 2)
                                moved = True
                                continue
                        if wh.startswith('shot %d keeps' % (k + 2)) and k + 2 < n:
                            hi2, _ = hi_of(k + 1)
                            room = min(hi2, c[n] - 1) - c[k + 2]
                            give = min(room, lo - hi)
                            if give > 0:
                                c[k + 2] += give
                                why[k + 1] = 'room for the events of shot %d' % (k + 1)
                                moved = True
                                continue
                        continue
                    if lo <= cur <= hi:
                        continue
                    new = min(max(cur, lo), hi)
                    why[k] = wl if new > cur else wh
                    c[k + 1] = new
                    moved = True
                if not moved:
                    break

    def bad_of(k, ts, te):
        b = beats[k]
        hs = _heads(b) if k > op else [(t, 0.0) for t, _ in _heads(b)]
        bad = [t for t, h in hs if t < ts + h - eps or t > te - _et(b) + eps]
        if b.key is not None and b.key > te - _kt(b) + eps:
            bad.append(b.key)
        bad += [t for t in cut_akeys(b) if t > te - _kt(b) + eps and t not in bad]
        return bad

    def hard():
        """The shots whose events no shift can seat (each one an F-CUT CHECK)."""
        out = 0
        for k, b in enumerate(beats):
            if not bad_of(k, c[k], c[k + 1]):
                continue
            hs = _heads(b) if k > op else [(t, 0.0) for t, _ in _heads(b)]
            hs += [(x, _eh(b) if k > op else 0.0) for x in ([b.key] if b.key is not None else []) + list(cut_akeys(b))]
            dmin = max(c[k] + h - t for t, h in hs)
            dmax = min([c[k + 1] - _et(b) - max(list(b.evs or []) + list(b.acts or []) or [c[k]])] +
                       ([c[k + 1] - _kt(b) - b.key] if b.key is not None else []) +
                       [c[k + 1] - _kt(b) - x for x in cut_akeys(b)])
            out += dmin > dmax + eps
        return out
    solve()
    if 'F-CUT' not in sc.keep and n > 1:
        h1 = hard()
        if h1:
            c1, why1 = list(c), dict(why)
            c[:] = orig
            why.clear()
            G_[0] = 0.1
            solve()
            if hard() >= h1:
                c[:] = c1
                why.clear()
                why.update(why1)
            G_[0] = 1
    stuck = sum(len(bad_of(k, c[k], c[k + 1])) for k in range(n))
    if not apply:
        return stuck
    for k in range(n - 1):
        if c[k + 1] != orig[k + 1]:
            sc.fixes.append(('cut %d|%d' % (k + 1, k + 2), 'F-CUT', 'cut at %s s' % fmt_t(orig[k + 1]), '%s s: %s' % (fmt_t(c[k + 1]), why.get(k, 'the margins'))))
    for k, b in enumerate(beats):
        b.ts, b.te = c[k], c[k + 1]
    for k, b in enumerate(beats):
        bad = bad_of(k, b.ts, b.te)
        if not bad:
            continue
        evs = list(b.evs or []) + list(b.acts or []) + ([b.key] if b.key is not None else []) + list(cut_akeys(b))
        hs = _heads(b) if k > op else [(t, 0.0) for t, _ in _heads(b)]
        hs += [(x, _eh(b) if k > op else 0.0) for x in ([b.key] if b.key is not None else []) + list(cut_akeys(b))]
        dmin = max(b.ts + h - t for t, h in hs)
        dmax = min([b.te - _et(b) - max(list(b.evs or []) + list(b.acts or []) or [b.ts])] +
                   ([b.te - _kt(b) - b.key] if b.key is not None else []) + [b.te - _kt(b) - x for x in cut_akeys(b)])
        if dmin <= dmax + eps and 'F-CUT' not in sc.keep:
            d = dmin if dmin > 0 else dmax
            d = math.ceil(d * 10 - eps) / 10.0 if d > 0 else math.floor(d * 10 + eps) / 10.0
            for t0_ in sorted(set(evs)):
                sc.tmap.append((b.i, float(t0_), round(max(0.0, t0_ + d), 1), 'the cut margin'))
            shift_events(sc, b, d)
            sc.fixes.append(('shot %d do' % (b.i + 1), 'F-CUT', 'events at %s s' % ', '.join(fmt_t(x) for x in bad),
                             'every event of the shot moved %+.1f s to sit inside it (%s–%s s)' % (d, fmt_t(b.ts), fmt_t(b.te))))
            if abs(d) > 1.0 + eps:
                sc.checks.append(('shot %d' % (b.i + 1), 'F-CUT', fill(C['retime_check'], n=b.i + 1, d='%+.1f' % d, a=b.ts, b=b.te)))
        elif b.get('_fight'):
            # 2.4.2: a fight shot's own margins
            sc.checks.append(('shot %d' % (b.i + 1), 'F-CUT', 'the events at %s s cannot sit inside the fight shot (%s–%s s; an event '
                              '1 s after its cut, the look before the blow %s s, the key event %s s before its cut): the shot is '
                              'too short for them; give the beat more seconds or move the blow later in it'
                              % (', '.join(fmt_t(x) for x in bad), fmt_t(b.ts), fmt_t(b.te), fmt_t(C.get('lead_head', 0.3)),
                                 fmt_t(_kt(b)))))
        else:
            sc.checks.append(('shot %d' % (b.i + 1), 'F-CUT', 'the events at %s s cannot sit 1 s inside the shot (%s–%s s; the key event '
                              '1.5 s before its cut): the shot is too short for them; split the beat or give it more seconds (a '
                              'key event 1.0 s before its cut is lost)' % (', '.join(fmt_t(x) for x in bad), fmt_t(b.ts), fmt_t(b.te))))
    return stuck


def shift_events(sc, b, d):
    """Every instant of a beat's do (both languages) moves by d seconds; the key moves with them."""
    src = b.get('do')

    def mv(tx):
        if not isinstance(tx, str) or not tx:
            return tx
        for t, a, e in sorted(instants(tx), key=lambda x: -x[1]):
            z = _num_end(tx, a)
            tx = tx[:a] + fmt_t(round(max(0.0, t + d), 1)) + tx[z:]
        return tx
    if isinstance(src, dict):
        b['do'] = {k: mv(v) for k, v in src.items()}
    else:
        b['do'] = mv(src)
    b.do_c = canon(b['do'])
    b.do_z = T(b['do'], 'zh') if isinstance(b['do'], dict) else (b.do_c if RX['han'].search(b.do_c) else '')
    b.evs = [x[0] for x in instants(b.do_c)]
    if b.key is not None:
        b.key = round(b.key + d, 1)
    for k, src_k in enumerate(b.line_src or []):
        if src_k == 'speech' and b.line_t[k] is not None:
            b.line_t[k] = round(b.line_t[k] + d, 1)
    if isinstance(b.get('contact'), dict) and isinstance(b['contact'].get('t'), (int, float)):
        b['contact'] = dict(b['contact'], t=round(b['contact']['t'] + d, 1))
    tm = RX['time_' + ('zh' if RX['han'].search(b.do_c) else 'en')].search(b.do_c)
    b.event_t = float(tm.group(1)) if tm else b.event_t
    # the acting items move with the beat's events (by, leak, lands, the turn and its second); 4.0.2:
    # a leak written {who, text: {en, zh}} too
    for k in ('by', 'leak', 'lands'):
        v = b.get(k)
        if isinstance(v, (dict, str)):
            b[k] = act_map(v, mv)
    tn = b.get('turn')
    if isinstance(tn, dict):
        tn = dict(tn)
        if isinstance(tn.get('t'), (int, float)) and not isinstance(tn.get('t'), bool):
            tn['t'] = round(max(0.0, tn['t'] + d), 1)
        if isinstance(tn.get('by'), dict):
            tn['by'] = {x: (mv(y) if x in ('en', 'zh') else y) for x, y in tn['by'].items()}
        elif isinstance(tn.get('by'), str):
            tn['by'] = mv(tn['by'])
        b['turn'] = tn
    b.acts = [round(max(0.0, t + d), 1) for t in (b.acts or [])]
    b.akeys = [round(max(0.0, t + d), 1) for t in (b.akeys or [])]
    if b.get('_lead'):
        b['_lead'] = [round(max(0.0, t + d), 1) for t in b['_lead']]


def authored_times(sc, beats):
    """Quick's explicit shot lengths and absolute speech windows. Never fit a lock by moving it."""
    sc.tmap = []
    start = 0
    for b in beats:
        b.ts, b.te = start, round(start + b['t'], 4)
        if b.te <= start:
            raise ValueError('shot %d: nonpositive t' % (b.i + 1))
        b.windows, b.line_src = [], []
        spoken = b.get('say') or []
        if len(spoken) != len(b.lines):
            raise ValueError('shot %d: line count changed' % (b.i + 1))
        last = start
        for ln in spoken:
            a, e = ln.get('t'), ln.get('until')
            if a is None or e is None or not last <= a < e <= b.te:
                raise ValueError('shot %d: check absolute say.t / until and speaking order' % (b.i + 1))
            b.windows.append((a, e))
            b.line_src.append('say')
            last = e
        start = b.te
    if sc.spec.get('dur') != start:
        raise ValueError('sum of beats[].t differs from dur')
    sc.dur, sc.dur_user, sc.dur_reason = start, True, 'authored cuts and speech'
    return start


def plan_times(sc, beats):
    if sc.spec.get('quick') is True:
        return authored_times(sc, beats)
    L = lib()
    n = len(beats)
    sc.tmap = []     # (beat index, the second as written, the resolved second, why)
    holds = [b for b in beats if b.type == 'hold' and L['beats']['hold'].get('min_t', 2) > (b.get('t') or 0)]
    fx = []
    plan = _allocate(sc, beats, False, fx)
    if holds and n > 1:
        # the hold keeps its own length
        # when its 6 s leaves events the cuts cannot serve
        def stuck_of(pl):
            t0 = 0
            for k, b in enumerate(beats):
                b.ts, b.te = t0, t0 + pl[1][k]
                t0 += pl[1][k]
            return cut_margins(sc, beats, pl[3], [pl[6](b, pl[2]) for b in beats], apply=False)
        s6 = stuck_of(plan)
        if s6:
            fx2 = []
            plan2 = _allocate(sc, beats, True, fx2)
            if stuck_of(plan2) < s6:
                plan, fx = plan2, fx2 + [('FORMAT', 'F-TIMING', 'the hold at 6 s', 'the hold at its own %s: 6 s pushed events toward '
                                          'the cuts' % ', '.join('%d s (shot %d)' % (plan2[1][b.i], b.i + 1) for b in holds))]
    dur, Ls, rate, mins, reason, user_dur, windows = plan
    for f in fx:
        if f[1].startswith('CHECK:'):
            sc.checks.append((f[0], f[1][6:], '%s: %s' % (f[2], f[3])))
        else:
            sc.fixes.append(f)
    sc.dur_reason = reason or sc.dur_reason
    sc.dur_user = user_dur
    sc.dur = dur
    t0 = 0
    for k, b in enumerate(beats):
        b.ts, b.te = num_t(t0), num_t(t0 + Ls[k])     # whole seconds stay ints; the opener's 0.5 s cut a float
        t0 += Ls[k]
    ws_all = [windows(b, rate) for b in beats]
    # the line's own second: say_t, a fourth item, or a speech
    # verb at one of the beat's instants, in order
    for b, ws in zip(beats, ws_all):
        own = list(b.line_t or [None] * len(ws))
        own += [None] * (len(ws) - len(own))
        if ws and any(x is None for x in own):
            sp = speech_instants(b.do_c or '', 'zh' if RX['han'].search(b.do_c or '') else 'en')
            j = 0
            for k in range(len(own)):
                if own[k] is None and j < len(sp):
                    own[k] = sp[j]
                    j += 1
        b.line_src = ['say' if (k < len(b.line_t or []) and b.line_t[k] is not None) else ('speech' if own[k] is not None else None)
                      for k in range(len(own))]
        b.line_t = own
    if getattr(sc, 'mode', 'scene') == 'scene' and n > 1:
        cut_margins(sc, beats, mins, ws_all, apply=True)
        for b in beats:
            b.ts, b.te = num_t(b.ts), num_t(b.te)
    first_real = 1 if (n > 1 and beats[0].get('opener_shot')) else 0
    if R6.speech():
        # the shots keep 4.0's lengths; the lines get v2 windows (syllables), start >= 1.0 s after their cut and
        # leave >= 0.7 s after them, the cuts moving locally where a neighbour has room
        R6.place_lines(sc, beats, mins, [R6.windows(b) for b in beats])
    for k, b in enumerate(beats):
        # line windows inside the shot, each from its own second when it has one
        ws = ws_all[k]
        if R6.speech():
            pass
        elif ws:
            # every line starts 1 s or more after its cut (a hook's first shot opens on its line)
            lead = 1
            if k == first_real and (sc.spec.get('role') == 'hook' or sc.spec.get('hook')):
                lead = 0
            floor0 = b.ts + lead
            a = floor0
            end_cap = b.te - (2 if k == n - 1 else 0)
            wins = []
            for j, w in enumerate(ws):
                lt = b.line_t[j] if j < len(b.line_t or []) else None
                if lt is not None and getattr(sc, 'mode', 'scene') == 'scene':
                    st = max(min(max(float(lt), a if wins else floor0), end_cap - w), a if wins else floor0)
                    if abs(st - lt) > 1e-6:
                        sc.fixes.append(('shot %d line' % (b.i + 1), 'F-TIMING', 'the line at %s s' % fmt_t(lt),
                                         '%s s, inside its shot (%s–%s s)' % (fmt_t(st), fmt_t(b.ts), fmt_t(b.te))))
                        sc.tmap.append((b.i, float(lt), float(st), 'the line\'s window'))
                    a = st
                wins.append((num_t(a), num_t(a + w)))
                a += w + 1
            b.windows = no_overlap(sc, b, wins, end_cap)
            if getattr(sc, 'mode', 'scene') == 'scene' and b.windows and (
                    float(b.windows[0][0]) < floor0 - 1e-6 or float(b.windows[-1][1]) > end_cap + 1e-6):
                sc.checks.append(('shot %d' % (b.i + 1), 'F-TIMING', 'the line%s of shot %d (%s–%s s) need%s %s s, more than the room '
                                  'from 1 s after its cut (%s s) to %s s%s: give the beat more seconds (a beat with a line is 4 s or more, '
                                  '5 s as the clip\'s last shot) or cut words' % (
                                      's' if len(ws) > 1 else '', b.i + 1, fmt_t(b.ts), fmt_t(b.te), '' if len(ws) > 1 else 's',
                                      fmt_t(sum(ws) + len(ws) - 1), fmt_t(floor0), fmt_t(end_cap),
                                      ' (the last shot keeps 2 s clear)' if k == n - 1 else '')))
        else:
            b.windows = []
        # an event time outside its shot moves inside it
        if b.event_t is not None and not (b.ts <= b.event_t < b.te):
            new_t = min(max(b.event_t, b.ts + 0.5), b.te - 0.5)
            new_t = float(int(round(new_t))) if b.te - b.ts > 1 else new_t
            if new_t >= b.te:
                new_t = b.ts
            b.shift_t = (b.event_t, new_t)
            sc.tmap.append((b.i, float(b.event_t), float(new_t), 'the event inside its shot'))
            b.event_t = new_t
    # one time source; every second the beat's own words name follows the resolved times (the do, GOAL and the
    # CAMERA/FOCUS quotes that come from the do); 4.0.2: a do clause that starts a line starts at the line's second
    speech_align(sc, beats)
    retime_beats(sc, beats)
    if getattr(sc, 'mode', 'scene') == 'scene' and n > 1:
        carry_events(sc, beats)
    return dur


def no_overlap(sc, b, wins, end_cap):
    """the line windows of a shot never overlap. A line's own second capped by the shot's end
    could start before the line before it ends ("12–14 s @mireille" and "13–16 s @jakob"): each window starts where the
    one before it ends, and when the last one runs past the shot's end the windows are packed back from it. A shot too
    short for its lines keeps them end to end from its first second (CHECK F-TIMING)."""
    if len(wins) < 2:
        return wins
    out = [(float(a), float(e)) for a, e in wins]
    for j in range(1, len(out)):
        a, e = out[j]
        if a < out[j - 1][1] - 1e-6:
            out[j] = (out[j - 1][1], out[j - 1][1] + (e - a))
    if out[-1][1] > float(b.te) + 1e-6:
        end = float(b.te)
        for j in range(len(out) - 1, -1, -1):
            a, e = out[j]
            if e > end + 1e-6:
                out[j] = (end - (e - a), end)
            end = out[j][0]
        if out[0][0] < float(b.ts) - 1e-6:
            a0 = float(b.ts)
            for j in range(len(out)):
                w = out[j][1] - out[j][0]
                out[j] = (a0, a0 + w)
                a0 += w
            sc.checks.append(('shot %d' % (b.i + 1), 'F-TIMING', 'the lines of shot %d need %s s, the shot holds %s s (%s–%s s): '
                              'they run end to end past its cut; cut words or give the beat more seconds'
                              % (b.i + 1, fmt_t(sum(e - a for a, e in out)), fmt_t(float(b.te) - float(b.ts)), fmt_t(b.ts), fmt_t(b.te))))
    res = [(num_t(a), num_t(e)) for a, e in out]
    for j, ((a0, e0), (a1, e1)) in enumerate(zip(wins, res)):
        if abs(float(a0) - float(a1)) > 1e-6:
            lt = b.line_t[j] if j < len(b.line_t or []) else None
            sc.fixes.append(('shot %d line' % (b.i + 1), 'F-TIMING', 'the line at %s s' % fmt_t(a0),
                             '%s s, after the line before it (no two lines at once)' % fmt_t(a1)))
            if lt is not None:
                sc.tmap.append((b.i, float(a0), float(a1), 'the line\'s window'))
    return res


LEAD_EN = re.compile(r'(?:^|[;.,:]\s*|\b(?:and|then)\s+)(?:[Aa]t\s*)$')
LEAD_ZH = re.compile(r'(?:^|[；。，：;,.]\s*)$')


def lead_instant(text, a):
    """True when the instant at offset a opens its clause ("…; at 25s she takes a pan", "；25秒时她…"), so the clause
    can move whole; a second after its verb ("slides the door shut at 15s", "…, on its corner, at 3.5s") cannot."""
    e = _num_end(text, a)
    if RX['han'].search(text):
        rest = re.split(r'[；。;]', re.sub(r'^\s*秒(?:时|的时候)?[，,]?', '', text[e:]))[0]
        return bool(LEAD_ZH.search(text[:a])) and len(rest.strip()) >= 2
    rest = re.split(r'[;.]\s|[;.]$', re.sub(r'^\s*s\b,?', '', text[e:]))[0]
    return bool(LEAD_EN.search(text[:a])) and len(re.findall(r'[A-Za-z@]+', rest)) >= 2


def carry_events(sc, beats):
    """an event of a beat's do whose second falls after the shot (on its cut or later) moves,
    with the rest of the do from it, to the start of the shot that holds that second; one before the shot moves to the
    end of the shot that holds it. ACTION then never names a second of another shot ("At 1s @sian strides into the rain
    … stops on the apron at 4s" in a 0.5–3 s shot). Only a clause that opens on its second moves (both languages); a
    second written after its verb stays, with the cut-margin CHECK. The moved clause names its subject."""
    def texts(do):
        return [x for _, x in act_items(do)]

    def subj_before(text, a):
        tags = re.findall(r'@[A-Za-z0-9_]+|the_[a-z0-9_]+', text[:a])
        return tags[-1] if tags else None

    def with_subject(tail, subj):
        """The moved clause names its subject: a verb with no subject gets the tag, a pronoun becomes the tag (in
        another shot a pronoun would point at that shot's people)."""
        tail = re.sub(r'^(?:[Aa]nd|[Tt]hen)\s+', '', tail or '')
        tail = tail[:1].upper() + tail[1:] if tail[:1].islower() else tail
        if not subj or not tail:
            return tail
        if RX['han'].search(tail):
            m = re.match(r'(\d+(?:\.\d+)?\s*秒(?:时|的时候)?[，,]?\s*)', tail)
            if m:
                rest = tail[m.end():]
                if re.match(r'[他她它](?![们])', rest):
                    rest = rest[1:]
                if not re.match(r'\s*(?:@|the_|他们|她们|[A-Z])', rest):
                    return tail[:m.end()].rstrip(' ，,') + ' ' + subj + ' ' + rest.lstrip()
            return tail
        m = re.match(r'([Aa]t\s*\d+(?:\.\d+)?\s*s\b,?\s*)', tail)
        if m:
            rest = tail[m.end():]
            pm = re.match(r'(?:he|she|it)\b\s*', rest)
            if pm:
                return tail[:m.end()] + subj + ' ' + rest[pm.end():]
            if re.match(r'[a-z]', rest) and not re.match(r'(?:they|his|her|their|its|the|a|an|both|each|one)\b', rest):
                return tail[:m.end()] + subj + ' ' + rest
        return tail
    for k in range(len(beats)):
        b = beats[k]
        if b.get('opener_shot'):
            continue
        for direction in (1, -1):
            j = k + direction
            if j < 0 or j >= len(beats) or beats[j].get('opener_shot'):
                continue
            nb = beats[j]
            tx = texts(b.get('do'))
            if not tx:
                continue
            if direction == 1:
                outs = [t for t, a, e in instants(tx[0]) if t >= float(b.te) - 0.05]
            else:
                outs = [t for t, a, e in instants(tx[0]) if t < float(b.ts) - 0.05]
            if not outs:
                continue
            t_cut = min(outs) if direction == 1 else max(outs)
            if not (float(nb.ts) - 0.05 <= t_cut < float(nb.te) - 0.05 or (direction == 1 and abs(t_cut - float(nb.ts)) < 0.06)):
                continue
            ok = True
            for x in tx:
                hit = [(t, a) for t, a, e in instants(x) if abs(t - t_cut) < 0.05]
                if not hit or not lead_instant(x, hit[0][1]):
                    ok = False
            if not ok:
                continue
            src = b.get('do')
            dst = nb.get('do')

            def move(x, y):
                if direction == 1:
                    head, tail = split_text_at(x, t_cut + 0.55)
                    subj = subj_before(x, len(head))
                    tail = with_subject(tail, subj)
                    if not head.strip(' .。'):
                        return x, y
                    y = (y or '').strip()
                    y = y[:1].upper() + y[1:] if y[:1].islower() else y
                    y2 = (tail.rstrip() + ('' if tail.rstrip().endswith(('.', '。')) else ('。' if RX['han'].search(tail) else '.'))
                          + ('' if RX['han'].search(tail) else ' ') + y).strip()
                    return head, y2
                # an event before the shot: from that instant to the next one moves to the end of the shot before
                ins = instants(x)
                pos = [a for t, a, e in ins if abs(t - t_cut) < 0.05][0]
                nxt = [a for t, a, e in ins if a > pos]
                m = re.search(r'(?:(?:\b(?:and|then)\s+)?\b(?:[Aa]t)\s*)$', x[:pos])
                c0 = m.start() if m else pos
                c1 = nxt[0] if nxt else len(x)
                if nxt:
                    m2 = re.search(r'(?:(?:\b(?:and|then)\s+)?\b(?:[Aa]t)\s*)$', x[:c1])
                    c1 = m2.start() if m2 else c1
                seg = x[c0:c1].strip(' ;,；，')
                rest = (x[:c0].rstrip(' ;,；，') + ('；' if RX['han'].search(x) else '; ') + x[c1:].lstrip(' ;,；，')).strip(' ;；')
                if not rest.strip(' .。'):
                    return x, y
                seg = with_subject(seg[0].upper() + seg[1:] if seg[:1].islower() else seg, subj_before(x, c0))
                y2 = ((y or '').rstrip(' .。') + ('。' if RX['han'].search(seg) else '. ') + seg).strip()
                if not y2.endswith(('.', '。')):
                    y2 += '。' if RX['han'].search(seg) else '.'
                return rest, y2
            if isinstance(src, dict):
                new_s, new_d = dict(src), dict(dst) if isinstance(dst, dict) else {}
                for lg in ('en', 'zh'):
                    if isinstance(src.get(lg), str):
                        d_old = dst.get(lg) if isinstance(dst, dict) else (dst if isinstance(dst, str) and
                                                                            (lg == 'zh') == bool(RX['han'].search(dst)) else '')
                        new_s[lg], new_d[lg] = move(src[lg], d_old or '')
                if isinstance(dst, str) and not isinstance(dst, dict):
                    for lg in ('en', 'zh'):
                        new_d.setdefault(lg, dst)
            else:
                ns, nd = move(src, dst if isinstance(dst, str) else '')
                new_s, new_d = ns, nd
            if canon(new_s) == canon(src):
                continue
            # the moved event is not the receiving shot's own: its camera cue and event second stay its own events'
            nb['_carried'] = sorted(set((nb.get('_carried') or []) + [x[0] for x in instants(canon(new_d)) if x[0] not in
                                                                      [y[0] for y in instants(canon(dst))]]))
            for bb, v in ((b, new_s), (nb, new_d)):
                bb['do'] = v
                bb.do_c = canon(v)
                bb.do_z = T(v, 'zh') if isinstance(v, dict) else (bb.do_c if RX['han'].search(bb.do_c) else '')
                bb.evs = [x[0] for x in instants(bb.do_c)]
                own = [m for m in RX['time_' + ('zh' if RX['han'].search(bb.do_c) else 'en')].finditer(bb.do_c)
                       if float(m.group(1)) not in (bb.get('_carried') or [])]
                bb.event_t = float(own[0].group(1)) if own else None
            if b.key is not None and abs(b.key - t_cut) < 0.05 and nb.key is None:
                nb.key, b.key = b.key, None
            sc.fixes.append(('shot %d do' % (b.i + 1), 'F-CUT', 'the event at %s s (shot %d, %s–%s s)' % (
                fmt_t(t_cut), b.i + 1, fmt_t(b.ts), fmt_t(b.te)), 'printed in shot %d (%s–%s s), which holds its second'
                % (nb.i + 1, fmt_t(nb.ts), fmt_t(nb.te))))
            C = lib()['v353']['cut']
            tight = [x for x in nb['_carried'] if x < float(nb.ts) + C['event_head'] - 1e-6 or x > float(nb.te) - C['event_tail'] + 1e-6]
            if tight:
                sc.checks.append(('shot %d' % (nb.i + 1), 'F-CUT', 'the event at %s s, written in the beat of shot %d, falls in '
                                  'shot %d (%s–%s s), less than 1 s inside it: give that beat the seconds its events need, '
                                  'or move the event' % (', '.join(fmt_t(x) for x in tight), b.i + 1, nb.i + 1,
                                                         fmt_t(nb.ts), fmt_t(nb.te))))


ARRIVE_EN = re.compile(r'\b(?:stops|stop|reaches|reach|arrives|arrive|halts|comes to a (?:stop|halt)|pulls up)\b', re.I)
ARRIVE_ZH = re.compile(r'停在|停下|站住|停住')     # 走到 / 来到 can start a walk ("25秒时 … 走到长躺椅边")


def arrivals(text, who):
    """[(second, offset, subject, leading)] of the arrivals a do names: a clause that opens on its second and stops
    or reaches somewhere ("at 13s @lou stops behind @danny's chair", "13秒时 @lou 停在…"), or a stop whose second follows
    it in the same sentence ("and stops on the apron at 4s"). The subject is the clause's first @tag, else the beat's
    person."""
    out = []
    zh = bool(RX['han'].search(text))
    ins = instants(text)
    for k, (t, a, e) in enumerate(ins):
        nxt = ins[k + 1][1] if k + 1 < len(ins) else len(text)
        after = text[e:nxt]
        after = re.split(r'[；。;.]', after)[0] if zh else re.split(r'[;.]\s', after)[0]
        if zh:
            after_c = after[:14]
        else:
            after_c = re.split(r',\s', after)[0]
        lead = lead_instant(text, a)
        prev_end = ins[k - 1][2] if k else 0
        before = text[prev_end:a]
        seg = re.split(r'[；。;]|\.\s', before)[-1]
        m_tag = re.search(r'@[A-Za-z0-9_]+|the_[a-z0-9_]+', after_c if lead else seg)
        subj = m_tag.group(0) if m_tag else who
        # the clause's subject is a person (a tag, a pronoun, or the beat's person before a bare verb), never a body part
        # or a thing ("at 9s her thumb taps the wheel once and stops", "@x 的手停在…")
        body = re.sub(r'^\s*(?:s\b)?[,，]?\s*', '', after_c) if not zh else re.sub(r'^\s*秒?(?:时|的时候)?[，,]?\s*', '', after_c)
        if zh:
            person = not re.match(r'(?:@[A-Za-z0-9_]+|the_[a-z0-9_]+|他|她|它)?\s*的', body) and \
                not re.match(r'(?:手|脚|头|眼|目光|刀|车|门)', body)
        else:
            person = bool(re.match(r"(?:@[A-Za-z0-9_]+|the_[a-z0-9_]+|he|she|they)(?!\s*'s)\b", body) or
                          (re.match(r'[a-z]+s\b', body) and not re.match(r'(?:his|hers|its|this)\b', body)))
        if lead and person and (ARRIVE_ZH if zh else ARRIVE_EN).search(after_c):
            out.append((t, a, subj, True))
        elif not lead and not zh and re.search(r'\bat\s*$', before) and ARRIVE_EN.search(seg):
            out.append((t, a, subj, False))
    return out


def arrive_align(sc, beats):
    """the second a do gives an arrival is the plan's: the move of that person whose arrival lies
    nearest (within 2.5 s) sets it, as MOVE, WHERE and the head print it ("7秒时 @noor … 停在霓虹灯底下" over MOVE
    "6–7.8 秒 … 7.8 秒时停下"). An arrival that would then fall outside its shot moves to the shot that holds it when its
    clause opens on the second (carry_events); one written after its verb stays, with CHECK B-TEXT-T naming both fields."""
    blk = sc.blk
    if not blk or not getattr(blk, 'moves', None):
        return
    changed = False
    for b in beats:
        tx = act_items(b.get('do'))
        if not tx:
            continue
        first = detect_items(b.get('do'))[0][1]
        for t, a, subj, lead in arrivals(first, b.who):
            mv = [m for m in blk.moves if m.get('who') == subj and abs(float(m['t1']) - t) <= 2.5]
            if not mv:
                continue
            t1 = round(float(min(mv, key=lambda m: abs(float(m['t1']) - t))['t1']), 1)
            if abs(t1 - t) < 0.3:
                continue
            inside = float(b.ts) + 0.05 <= t1 <= float(b.te) - 0.05
            if not inside and not lead:
                sc.checks.append(('shot %d' % (b.i + 1), 'B-TEXT-T', 'beat do: %s arrives at %s s, blocking.moves: at %s s, '
                                  'outside this shot (%s–%s s); write one second in both fields' % (
                                      subj, fmt_t(t), fmt_t(t1), fmt_t(b.ts), fmt_t(b.te))))
                continue
            if not all(any(abs(x - t) < 0.05 for x, _, _ in instants(v)) for _, v in tx):
                continue
            new = act_map(b.get('do'), lambda x, a0=t, z=t1: set_instant(x, a0, z))
            sc.fixes.append(('shot %d do' % (b.i + 1), 'F-TIME', '%s arrives at %s s' % (subj, fmt_t(t)),
                             '%s s, the arrival in blocking.moves (MOVE and WHERE print it)' % fmt_t(t1)))
            sc.tmap.append((b.i, float(t), float(t1), 'the move\'s arrival'))
            b['do'] = new
            b.do_c = canon(new)
            b.do_z = T(new, 'zh') if isinstance(new, dict) else (b.do_c if RX['han'].search(b.do_c) else '')
            b.evs = [x[0] for x in instants(b.do_c)]
            tm = RX['time_' + ('zh' if RX['han'].search(b.do_c) else 'en')].search(b.do_c)
            b.event_t = float(tm.group(1)) if tm else None
            changed = True
            tx = act_items(b.get('do'))
            first = detect_items(b.get('do'))[0][1]
    if changed:
        carry_events(sc, beats)


QUOTE_SPANS = re.compile(r'"[^"\n]*"|“[^”\n]*”|\{[^{}\n]*\}|「[^」\n]*」')


def retime_text(sc, text, bi, where=None, own=False):
    """every second a text names (at 29s, (2.4 s), 第29秒, 29秒时) follows the shift map of the resolved times, the
    moves composed in the order they were made. own=True (a beat's own do): only that beat's moves, and not the cut-margin
    moves the do already carries. Quotes and spoken lines stay as written."""
    tm = getattr(sc, 'tmap', None)
    if not text or not isinstance(text, str) or not tm:
        return text
    steps = [(f, t) for i, f, t, why in tm if not own or (i == bi and why != 'the cut margin')]
    if not steps:
        return text

    def follow(t):
        cur = t
        for f, to in steps:
            if abs(f - cur) < 0.05:
                cur = to
        return cur
    prot = [(m.start(), m.end()) for m in QUOTE_SPANS.finditer(text)]
    new = text
    for t, a, e in sorted(instants(text), key=lambda x: -x[1]):
        if any(x <= a < y for x, y in prot):
            continue
        to = follow(t)
        if abs(to - t) < 1e-6:
            continue
        z = _num_end(new, a)
        new = new[:a] + fmt_t(to) + new[z:]
    if new != text and where:
        sc.fixes.append((where, 'F-TIME', text, new))
    return new


def retime_beats(sc, beats):
    """the shift map applied to each beat's do (both languages); its instants, event second and key follow."""
    if not sc.tmap:
        return
    for b in beats:
        src = b.get('do')
        if isinstance(src, dict):
            new = {k: retime_text(sc, v, b.i, own=True) for k, v in src.items()}
        else:
            new = retime_text(sc, src, b.i, own=True)
        if new == src:
            continue
        sc.fixes.append(('shot %d do' % (b.i + 1), 'F-TIME', canon(src), canon(new) + ' (the seconds of the resolved times)'))
        b['do'] = new
        b.do_c = canon(new)
        b.do_z = T(new, 'zh') if isinstance(new, dict) else (b.do_c if RX['han'].search(b.do_c) else '')
        b.evs = [x[0] for x in instants(b.do_c)]
        tm = RX['time_' + ('zh' if RX['han'].search(b.do_c) else 'en')].search(b.do_c)
        if tm:
            b.event_t = float(tm.group(1))
        b.shift_t = None
        if b.key is not None:
            for i, f, t2, why in sc.tmap:
                if i == b.i and why != 'the cut margin' and abs(f - b.key) < 0.05:
                    b.key = t2


def num_t(x):
    """A window edge: an int when whole, else one decimal."""
    return int(round(x)) if abs(x - round(x)) < 1e-6 else round(x, 1)


# ---------------------------------------------------------------- 4.0: the blocking module wired in
# Blocking (scripts/blocking.py) is built after plan_times from the writer's own who/to/with and the resolved times. It
# decides presence (who is in the place at each second), the line of action and the camera side, which set-ups are
# eligible, what each set-up sees of each face, the screen order and the thirds, the marks in view and behind a face,
# the opener of a cut-in clip, the WHERE / MOVE / WHERE EVERYONE IS texts and the B-lint. Old bibles without a plan get
# the auto plan, so the same code runs for every spec.

VIS_OF = {'front': 'face', 'three_quarter': 'face', 'profile': 'side', 'back': 'back', 'absent': 'unseen'}
ARM_EN = re.compile(r"\b(?:holds?|holding|held)\b[^.;,]{0,40}?\bout\b|\breach(?:es|ing)?\b|\bpoint(?:s|ing)?\b(?=\s+(?:at|to|toward|the|her|his))"
                    r"|\boffer(?:s|ing)?\b|\bextend(?:s|ing)?\b|\bstretch(?:es|ing)? out\b|\bthrusts?\b", re.I)
ARM_ZH = re.compile(r'伸出|递给|递过|递向|指着|指向|伸手')
LOOK_EN = re.compile(r"\b(?:looks?|looking|stares?|staring|gazes?|gazing|glances?|glancing|peers?|peering|watch(?:es|ing)?)"
                     r"(?:\s+(?:up|down|out|over|across|back|around|round|straight|hard|again))*\s+(?:at|to|toward|towards|into|over|across|on)\s+"
                     r"([^,;.:!?]+)", re.I)
LOOK_ZH = re.compile(r'(?:看着|望着|盯着|看向|望向|抬头看|低头看|瞥向|注视着)([^，；。,;.：！？]{1,24})')


def spec_beat(sc, b):
    """The writer's own beat item that a shot came from ({} for an added shot)."""
    raw = [x for x in (sc.spec.get('beats') or []) if isinstance(x, dict)]
    return raw[b.src] if isinstance(b.src, int) and 0 <= b.src < len(raw) and not b.get('_auto') else {}


def blk_people(sc):
    """(people, groups) for the blocking module: a tag of several people (a group, or a count above one) is placed as one
    block and counted by its members."""
    ppl, groups = [], {}
    for p in dict.fromkeys(sc.cast + sc.extras):
        if p not in sc.people:
            continue
        n = people_count(sc, p)[0]
        if sc.P(p).get('kind') == 'group' or n > 1:
            groups[p] = n
        else:
            ppl.append(p)
    return ppl, groups


def blk_input(sc, beats, sb):
    """The shots as the blocking module's beats: the writer's partner (`to`, else the writer's `with`), the resolved
    window, the line of a speaker on screen, and `cross` mapped from spec beat indices onto the shots."""
    cr0 = sb.get('cross')
    if cr0 is not None and not isinstance(cr0, list):
        # 2.4.2: `blocking.cross: true` (no beat named) crashed the build (TypeError, exit 4); now a CHECK, no cross made
        if cr0 is not False:
            msg = ('blocking.cross is %s: it takes the beat indices (0-based) where the camera may cross the line, e.g. [5], '
                   'or `cross: true` on that beat itself; no cross was made' % json.dumps(cr0))
            if ('blocking.cross', 'B-CROSS', msg) not in sc.checks:
                sc.checks.append(('blocking.cross', 'B-CROSS', msg))
        cr0 = []
    cross_src = {x for x in (cr0 or []) if isinstance(x, int) and not isinstance(x, bool)}
    out = []
    for b in beats:
        to = b.get('to') if isinstance(b.get('to'), str) else b.raw_with
        cr = bool(b.get('cross')) or (b.src in cross_src and not b.part)
        b.cross_shot = cr
        d = {'i': b.i, 'ts': float(b.ts), 'te': float(b.te), 'who': b.who, 'to': to, 'thing': b.thing_key,
             'type': b.type, 'cross': cr, 'do': b.get('do'),
             'say': [l for l, vo in zip(b.lines, (b.line_vo or []) + [False] * len(b.lines)) if not vo] or None}
        if cr and cross_motivated(sc, b):
            d['cross_motive'] = True     # 2.4.2: a fight's peak, fall, throw or hit on the place carries the cross
        out.append(d)
    return out


CROSS_THROW = re.compile(r"\b(?:throws?|threw|thrown|flings?|flung|hurls?|hurled|tosses|tossed|sweeps?|swept|slams?|slammed|"
                         r"drives? \S+ (?:back )?(?:into|against)|knocks? \S+ (?:down|over|into))\b|摔|扔|甩出|掀翻|撂倒|撞进|撞到|砸进", re.I)


def fight_carrier(sc, b):
    """2.4.2: a fight shot (`_fight`) whose own action carries a short camera move: a blow or a grab (its needs, a
    contact), or a fall, a crash, a throw or a body driven into the place in its `do`."""
    if not b.get('_fight'):
        return False
    if {'hit', 'grab'} & set(b.needs or ()) or isinstance(b.get('contact'), dict):
        return True
    for txt in (canon(b.get('do')), T(b.get('do'), 'zh') if isinstance(b.get('do'), dict) else ''):
        if txt and (LAYOUT_SPECTACLE.search(txt) or CROSS_THROW.search(txt) or RX['grab_en'].search(txt)
                    or RX['grab_zh'].search(txt) or RX['blow_en'].search(txt) or RX['blow_zh'].search(txt)):
            return True
    return False


def cross_motivated(sc, b):
    """2.4.2: a cross of the line (`blocking.cross`) a fight motivates without a walk: in a fight clip (fight_clip), the
    peak, a fall or a throw, a crash, a splash or a body driven into the place in the beat's own `do`. Its camera
    crosses with the action (no CHECK B-CROSS for a missing move)."""
    if not fight_clip(getattr(sc, 'spec', None)):
        return False
    if b.get('peak'):
        return True
    for txt in (canon(b.get('do')), T(b.get('do'), 'zh') if isinstance(b.get('do'), dict) else ''):
        if txt and (LAYOUT_SPECTACLE.search(txt) or CROSS_THROW.search(txt)):
            return True
    return False


POSE_EN = re.compile(r"\b(?:(sits?(?: down| up| back)?|sitting|seated|sat(?: down)?|perched)|(crouch(?:es|ing)?|squats?|squatting|"
                     r"hunker(?:s|ing)?(?: down)?)|(kneels?(?: down)?|kneeling|knelt|"
                     # the kneeling phrases ("drops to his knees", "falls to her knees", "sinks to the floor")
                     r"(?:drops?|dropping|dropped|falls?|falling|fell|sinks?|sinking|sank|goes|going|went|gets?|getting|got|"
                     r"comes?|coming|came|slumps?|slumping|slumped|collapses?|collapsing|collapsed)(?: down)? (?:on)?to "
                     r"(?:his|her|their|its|both|one) knees?|(?:sinks?|sinking|sank|slumps?|slumping|slumped)(?: down)? to "
                     r"the (?:floor|ground)|on (?:his|her|their|both|one) knees?)|"
                     r"(lies(?: down)?|lying|lay down)|"
                     r"(lean(?:s|ing)? (?:back )?against)|(stands?(?: up)?|standing|stood|gets? up|getting up|rises|rising|"
                     r"climbs? to (?:his|her|their) feet))\b", re.I)
POSE_ZH = re.compile(r'(坐在|坐着|坐到|坐下|坐回|坐)|(蹲在|蹲着|蹲下|蹲)|(跪在|跪着|跪下|跪)|(躺在|躺着|躺下|躺)|(靠在)|(站在|站着|站起来|站起身|起身|站)')
POSE_KEYS = ('sits', 'crouches', 'kneels', 'lies', 'leans', 'stands')
POSE_OBJ_EN = re.compile(r"\s+(?:the|a|an|this|that|these|those|his|her|their|its|my|your|our|it|them|him|some|each|every)\b"
                         r"(?!\s+(?:moment|while|second|seconds|beat|beats|long|little|minute|minutes|time|whole|full)\b)", re.I)
POSE_SUB_EN = re.compile(r"\b(?:that|which|where|whose|inside|there|here)\s*(?:\w+ly\s+)?$", re.I)


def pose_not_own(clause, m, zh):
    """a posture verb that is not the person's own posture: a transitive use with an object right after it
    ("@guard stands the lamp on the bench", "inside lies the old bet paper") or a subordinate clause about a thing
    ("the lamp that stands on the bench"); ZH: 把 + object before the verb (把灯立/放…)."""
    g = next(i for i, x in enumerate(m.groups()) if x)
    if zh:
        before = clause[max(0, m.start() - 8):m.start()]
        return '把' in before
    if g == 2 and re.match(r'(?i)on\b', m.group(0)):
        # 2.3.0: "on her knees" after a thing is where the thing rests ("the small backpack on her knees", "sand on her
        # knee"); a posture only after the person, a pronoun or a posture word ("@ida on her knees", "down on his knees")
        prev = re.findall(r"[@\w'’-]+", clause[:m.start()])
        last = prev[-1].lower() if prev else ''
        if prev and not (last.startswith('@') or last in POSE_ON_KNEES):
            return True
    if g in (2, 4):      # the kneeling phrases and 'leans against' carry their own preposition
        return False
    if POSE_OBJ_EN.match(clause[m.end():]):
        return True
    # a possessed subject is a part or a thing of the person, not their posture: "@matteo's floury hand lies over
    # her hand", "her head lies on his shoulder"
    if POSE_POSS_EN.search(clause[:m.start()]):
        return True
    return bool(POSE_SUB_EN.search(clause[:m.start()]))


POSE_ON_KNEES = {'he', 'she', 'they', 'is', 'are', 'was', 'were', 'down', 'back', 'still', 'already', 'stays', 'remains', 'sits',
                 'kneels', 'sinks', 'drops', 'falls', 'gets', 'goes', 'comes', 'up', 'now', 'and', 'then', 'both', 'all'}
POSE_POSS_EN = re.compile(r"(?:['\u2019]s|\b(?:his|her|their|its))\s+(?:[\w-]+\s+){0,2}[\w-]+\s+$", re.I)

# 2.3.0: a posture verb that is a change ("sits down", "drops to his knees", "stands up", \u5750\u4e0b, \u8dea\u4e0b, \u7ad9\u8d77\u6765) is an event
# inside its beat, never the state the beat (or the clip) starts in; "sits at", "seated", \u5750\u5728, \u5750\u7740 are states
POSE_CHANGE_EN = re.compile(r"(?:\b(?:sits?|sat|sitting|lies|lay|lying|kneels?|knelt|kneeling|crouch(?:es|ing)?|hunker(?:s|ing)?) "
                            r"down\b|\bsits? up\b|\b(?:stands?|standing|stood) up\b|\bgets? up\b|\bgetting up\b|\brises\b|\brising\b|"
                            r"\bclimbs? to\b|(?:drops?|dropping|dropped|falls?|falling|fell|sinks?|sinking|sank|goes|going|went|gets?|"
                            r"getting|got|comes?|coming|came|slumps?|slumping|slumped|collapses?|collapsing|collapsed)(?: down)? (?:on)?to )",
                            re.I)
POSE_CHANGE_ZH = re.compile(r'\u5750\u4e0b|\u5750\u5230|\u5750\u56de|\u8e72\u4e0b|\u8dea\u4e0b|\u8eba\u4e0b|\u7ad9\u8d77\u6765|\u7ad9\u8d77\u8eab|\u8d77\u8eab')


def pose_is_change(m, zh):
    """the matched posture verb is a change of posture (an event), not a state."""
    return bool((POSE_CHANGE_ZH if zh else POSE_CHANGE_EN).match(m.group(0)))


COORD_EN = re.compile(r"((?:@\w+|[A-Z][\w'-]+)(?:\s*,\s*(?:@\w+|[A-Z][\w'-]+))*,?\s+(?:and|&)\s+(?:@\w+|[A-Z][\w'-]+))"
                      r"(?:\s+(?:both|all|each))?\s+(?:\w+ly\s+)?$")
COORD_ZH = re.compile(r'((?:@\w+\s*(?:和|与|跟|、|同)\s*)+@\w+)\s*(?:都|一起|并排|两人|俩)?\s*$')


def pose_subjects(sc, before, present, who, zh):
    """The people a posture verb belongs to: its subject, and every person of a coordinated subject right before the
    verb ("@marcus and @helene sit at the table", "@a 和 @b 坐在桌边"); the verb's own subject is always one of them."""
    m = (COORD_ZH if zh else COORD_EN).search(before)
    if not m:
        return [who]
    refs = [r[1] for r in person_refs(sc, m.group(1), present)]
    out = list(dict.fromkeys([r for r in refs if r]))
    return out if who in out else [who]


def pose_rows(sc, beats, sb, carry):
    """the posture of each person by second, for the opener, START, END and every WHERE: the
    spec's own `pose` (blocking.start, a move's arrival), the previous generation's end, the posture verbs of the beats'
    own words (sits, crouches, kneels, lies, leans against, stands up; 坐、蹲、跪、躺、靠在、站起来) at their second, the
    screenplay's `end` after the person's last move. {tag: [(t, key)]}; standing is the default."""
    out = {}
    people = [p for p in sc.people if not sc.is_animal(p)]
    # local patch if1: an animal's posture is never read from the words, but the writer's own `pose` (blocking.start,
    # a move's arrival, the previous part's end) is kept: a cat set to `lies` no longer opens "standing"
    animals = [p for p in sc.people if sc.is_animal(p)]
    if not people and not animals:
        return out

    def add(tag, t, key, prio=0):
        # one posture per second; the writer's own `pose` (prio 1) wins over a posture read from the words
        if (tag in people or (prio >= 1 and tag in animals)) and key in POSE_KEYS:
            d_ = out.setdefault(tag, {})
            t_ = round(float(t), 3)
            if t_ not in d_ or prio >= d_[t_][0]:
                d_[t_] = (prio, key)
    pe = (carry or {}).get('poses') if isinstance(carry, dict) else None
    if isinstance(pe, dict):
        for tag, key in pe.items():
            add(tag, 0.0, key, 1)       # the previous generation's END posture carries over
    st = sb.get('start') if isinstance(sb.get('start'), dict) else {}
    for tag, v in st.items():
        if isinstance(v, dict) and v.get('pose') in POSE_KEYS:
            add(tag, 0.0, v['pose'], 1)
    first_real = next((b for b in beats if not b.get('opener_shot')), None)
    mvs = [m for m in (sb.get('moves') or []) if isinstance(m, dict) and isinstance(m.get('t0'), (int, float))]

    def change_t(who, key, b):
        """2.3.0: the second an untimed change of posture happens in beat b: a move of that person in the beat that ends
        in it already says it (None); else the end of their move in the beat (they walk, then sit); else a moment into
        the beat, never its first frame (the beat opens on the posture before)."""
        ts, te = float(b.ts), float(b.te)
        own = [m for m in mvs if m.get('who') == who and ts - 0.05 <= float(m['t0']) < te]
        if any(m.get('pose') == key for m in own):
            return None
        if own:
            m = min(own, key=lambda m_: float(m_['t0']))
            return float(m.get('t1') if isinstance(m.get('t1'), (int, float)) else m['t0'])
        return ts + min(1.0, (te - ts) / 2.0)

    def scan(text, b, zh):
        if not text:
            return
        present = [p for p in dict.fromkeys([b.who, b['with']] + people) if p]
        t_default = 0.0 if b is first_real else float(b.ts)
        # a colon closes a clause too ("... stops dead at 3.5s: @watchman sits asleep on the bench" -
        # the watchman sits from the start, not from the banker's 3.5 s)
        for clause in re.split(r'[;；。:：]|[.,，](?:\s|$)|\band then\b|\bthen\b', text):
            rx = POSE_ZH if zh else POSE_EN
            for m in rx.finditer(clause):
                if pose_not_own(clause, m, zh):
                    continue
                key = POSE_KEYS[next(i for i, g in enumerate(m.groups()) if g)]
                who = verb_subject(sc, clause, m, present, b.who)
                if not who or who not in people:
                    continue
                ins = instants(clause[:m.start()]) or instants(clause)
                for w_ in pose_subjects(sc, clause[:m.start()], present, who, zh):
                    if ins:
                        add(w_, ins[-1][0], key)
                    elif pose_is_change(m, zh):
                        t_c = change_t(w_, key, b)
                        if t_c is not None:
                            add(w_, t_c, key)
                    else:
                        add(w_, t_default, key)
    for b in beats:
        if b.get('opener_shot'):
            continue
        en = canon(b.get('do'))
        if en and not RX['han'].search(en):
            scan(en, b, False)
        elif b.do_z:
            scan(b.do_z, b, True)
    e = sc.spec.get('end')
    if e and beats:
        lastb = beats[-1]
        en = canon(e)
        txt, zh = (en, False) if en and not RX['han'].search(en) else (T(e, 'zh'), True)
        rx = POSE_ZH if zh else POSE_EN
        for clause in re.split(r'[;；。:：]|[.,，](?:\s|$)', txt or ''):
            for m in rx.finditer(clause):
                if pose_not_own(clause, m, zh):
                    continue
                key = POSE_KEYS[next(i for i, g in enumerate(m.groups()) if g)]
                who = verb_subject(sc, clause, m, people, None)
                if not who or who not in people:
                    continue
                t_last = 0.0
                for mv in sb.get('moves') or []:
                    if isinstance(mv, dict) and mv.get('who') == who and isinstance(mv.get('t1'), (int, float)):
                        t_last = max(t_last, float(mv['t1']))
                add(who, max(t_last, float(lastb.ts) if t_last == 0.0 else t_last), key)
    for mv in sb.get('moves') or []:
        if isinstance(mv, dict) and mv.get('pose') in POSE_KEYS and isinstance(mv.get('t1'), (int, float)):
            add(mv.get('who'), mv['t1'], mv['pose'], 1)
    return {k: sorted((t_, pk[1]) for t_, pk in v.items()) for k, v in out.items()}


MASS_EN = re.compile(r"\b(?:handfuls?|heaps?|piles?|stacks?|bundles?|bunch(?:es)?|some|savings|money|change|cents|pennies|coins|"
                     r"crumbs|sand|flour|grain|seeds|ash(?:es)?|beads|sweets|petals|scraps|notes|banknotes|bills)\b", re.I)
MASS_ZH = re.compile(r'一把|一堆|一叠|一摞|一捆|一束|一些|几枚|几个|零钱|硬币|攒下的钱|钱|碎屑|沙|面粉|种子|珠子|花瓣|纸币|钞票')


def mass_thing(th):
    """a thing the bible names as a mass or a handful ("one dollar and eighty-seven cents", the coins, 一把零钱)
    with no `count` and no measure word of its own takes no exact count ("exactly one coin" was printed for a handful)."""
    if not isinstance(th, dict) or th.get('count') is not None or th.get('mw'):
        return False
    for k in ('name', 'tag'):
        v = th.get(k)
        if not v:
            continue
        en, zh = canon(v), T(v, 'zh')
        if (en and not RX['han'].search(en) and MASS_EN.search(en)) or (zh and RX['han'].search(zh) and MASS_ZH.search(zh)):
            return True
    return False


def held_words(sc, tag, t, lang):
    """the props a person holds at second t, in words ("the tin mug in his hand", 手里拿着锡杯), from the props'
    state rows and holders; '' when the hands are empty."""
    items, worn = [], []
    for key, pv in (sc.props or {}).items():
        if not isinstance(pv, dict):
            continue
        nm = T((sc.things.get(key) or {}).get('tag') or (sc.things.get(key) or {}).get('name') or pv.get('name'), lang) \
            or key.replace('_', ' ')
        r = state_row(sc, key, t) if pv.get('states') else None
        if r and len(r) > 3:
            w_en, w_zh = canon(r[3]), T(r[3], 'zh')
            if (WORN_EN.search(w_en) or WORN_ZH.search(w_zh)) and tag in (w_en + ' ' + w_zh):
                worn.append(nm + ('' if lang == 'zh' else ' ') + sc.T(r[3]).strip().rstrip('.。'))     # worn: as the row says
                continue
        h = row_holder(sc, key, t)
        if h is None and not pv.get('states'):
            h = pv.get('holder') if prop_place(sc, key, t) is None else None
        if h != tag:
            continue
        items.append(nm)
    if not items and not worn:
        return ''
    V = lib()['v403']['held']
    sep = '，' if lang == 'zh' else ', '
    if not items:
        return sep.join(worn)
    if lang == 'zh':
        return sep.join([fill(T(V, 'zh'), what='、'.join(items))] + worn)
    poss = {'he': 'his', 'she': 'her', 'it': 'its'}.get(sc.P(tag).get('pronoun') or 'they', 'their')
    return sep.join([fill(T(V, 'en'), what=' and '.join(items), poss=poss)] + worn)


def place_line_side(sc, sb):
    """2.3.2: higgsfield-location-skill's plan puts `line_side` and `action_line` into the place object. `line_side`
    is read as `blocking.line_side` when the spec gives none (a NOTE); both given and different: the spec's wins (a CHECK
    naming both). `action_line` is a note of the card: the engine draws the line between the two main people itself."""
    pl = sc.place if isinstance(sc.place, dict) else {}
    pls = pl.get('line_side')
    root = ('bible.places.%s' % sc.place_key) if sc.place_key else 'place'
    seen = getattr(sc, '_line_side_said', None)
    if seen is None:
        seen = sc._line_side_said = set()
    if isinstance(pls, str) and pls:
        own = sb.get('line_side')
        if not own:
            sb['line_side'] = pls
            if 'note' not in seen:
                sc.fixes.append(('%s.line_side' % root, 'F-SCHEMA', 'the location card plan\'s line_side "%s"' % pls,
                                 'read as blocking.line_side'))
        elif own != pls and 'check' not in seen:
            sc.checks.append(('blocking.line_side', 'F-SCHEMA', 'blocking.line_side "%s" and %s.line_side "%s" (the location '
                              'card plan) name different sides; the spec\'s blocking.line_side is used: keep one of them'
                              % (own, root, pls)))
            seen.add('check')
        seen.add('note')
    if pl.get('action_line') and 'action' not in seen:
        sc.fixes.append(('%s.action_line' % root, 'F-SCHEMA', "the location card plan's line of action",
                         'kept as a note: the engine draws the line between the two main people itself (line_side gives its side)'))
        seen.add('action')


def blk_build(sc, beats):
    """sc.blk after plan_times: the place's plan (or the auto plan), the spec's `blocking`, the previous
    part's end when it continues in the same place, the shots with their resolved windows."""
    sc.blk = None
    sc.opener = None
    sc._geo = {}
    if sc.mode == 'pass' or not beats:
        return
    spec = sc.spec
    sb = json.loads(json.dumps(spec.get('blocking'), ensure_ascii=False)) if isinstance(spec.get('blocking'), dict) else {}
    place_line_side(sc, sb)      # 2.3.2: the location card plan's `line_side` in `place`
    src2shot = {}
    for b in beats:
        if not b.get('opener_shot'):
            src2shot.setdefault(b.src, b.i)
    for m in sb.get('moves') or []:
        if isinstance(m, dict) and isinstance(m.get('beat'), int):
            m['beat'] = src2shot.get(m['beat'], m['beat'])
    if isinstance(spec.get('opener'), dict) and not isinstance(sb.get('opener'), dict):
        sb['opener'] = dict(spec['opener'])     # `opener: {"setup": X}` forces the opener's set-up
    if not getattr(sc, 'opener_mode', None):
        sb['opener'] = False        # no opener only with `opener: false` (and pass/face modes, a scene with nobody)
    elif beats and beats[0].get('opener_shot'):
        # during the opener everyone stands at their own spot; a move or a turn written to start inside it
        # starts when it ends (a NOTE)
        oe = float(beats[0].te)
        for key in ('moves', 'turns'):
            for m in sb.get(key) or []:
                if not isinstance(m, dict):
                    continue
                tk = 't0' if key == 'moves' else 't'
                t0 = m.get(tk)
                if t0 is None and key == 'moves' and isinstance(m.get('beat'), int):
                    continue
                t0 = float(t0 or 0)
                if t0 < oe - 1e-6:
                    if key == 'moves' and isinstance(m.get('t1'), (int, float)) and float(m['t1']) < oe + 0.3:
                        m['t1'] = round(oe + (float(m['t1']) - t0), 2)
                    m[tk] = oe
                    sc.fixes.append(('blocking', 'B-OPENER', '%s of %s at %s s' % ('move' if key == 'moves' else 'turn', m.get('who'), fmt_t(t0)),
                                     'starts at %s s: the opener holds everyone at their own spot' % fmt_t(oe)))
    carry = sc.carry or {}
    here = sc.place_key or T(sc.place.get('name'), 'en')
    same = bool(carry) and carry.get('place') == here
    prev_end = carry.get('blocking') if same and isinstance(carry.get('blocking'), dict) else None
    route = (join_route(sc) or {}).get('route') if carry else None
    cut_in = (not carry) or route == 'cut'
    ppl, groups = blk_people(sc)
    tags = list(ppl) + list(groups)
    pron = {p: sc.P(p).get('pronoun') for p in tags if sc.P(p).get('pronoun')}
    names = {p: {'name': sc.P(p).get('name'), 'kind': 'animal' if sc.is_animal(p) else sc.P(p).get('kind'),
                 'label': sc.label(p) if not p.startswith('@') else None} for p in tags}
    shots_in = blk_input(sc, beats, sb)
    sb['cross'] = []      # mapped onto the shots by blk_input (spec beat indices -> shot indices)
    synth_exits(sc, beats, sb)
    pending = [m for m in sb.get('moves') or [] if isinstance(m, dict) and m.get('_synth') and m.get('to') is None]
    if pending:
        # an exit with no exit mark in the plan: out past the nearer side of the card's view, from where the person
        # stands when the beat starts (a first pass without these moves finds that spot)
        sb0 = dict(sb, moves=[m for m in sb['moves'] if m not in pending])
        pre = BK.Blocking(sc.place, ppl, groups, sb0, prev_end, shots_in, sc.dur, sc.lang, spec.get('sides'),
                          aspect=sc.aspect, cut_in=cut_in, pronouns=pron, names=names)
        r = BK.unit(pre.card_facing + 90)
        for m in pending:
            st = pre.at(m['who'], m['t0'])
            if not st['present']:
                sb['moves'].remove(m)
                continue
            lat = BK.dot(BK.sub(st['xy'], pre.card_cam), r)
            sgn = 1.0 if lat >= 0 else -1.0
            m['to'] = [round(st['xy'][0] + r[0] * sgn * 3.5, 2), round(st['xy'][1] + r[1] * sgn * 3.5, 2)]
    # the postures by second, the props in hand, the previous END word for word (a continuation's opener)
    poses = pose_rows(sc, beats, sb, carry if same else None)
    # a person who starts on a spot named for a seat with no posture said anywhere stands there in START, END and the
    # opener; the writer is told (B-SEAT tip), the script does not guess
    for tag, v in ((sb.get('start') or {}).items() if isinstance(sb.get('start'), dict) else []):
        at = v.get('at') if isinstance(v, dict) else None
        if isinstance(at, str) and not any(t_ <= 0.01 for t_, _ in poses.get(tag) or []) and \
                re.search(r'(?:^|_)(?:seat|seats|chair|sofa|couch|armchair|stool|bench|pew|bunk|settee|berth)(?:_|$)', at.lower()):
            tip = ('B-SEAT: %s starts at the spot "%s" and no posture is set, so START, END and the opener say "stands"; '
                   'if %s sits or lies there, set start.%s.pose ("sits", "lies").' % (tag, at, tag, tag))
            if tip not in sc.tips:
                sc.tips.append(tip)
    bw = carry.get('blocking_words') if same and isinstance(carry.get('blocking_words'), dict) else {}
    prev_words = bw.get('items') if bw.get('lang') == sc.lang else None
    kw = dict(aspect=sc.aspect, cut_in=cut_in, pronouns=pron, names=names, poses=poses,
              held_fn=lambda tag, t, lg: held_words(sc, tag, t, lg), prev_words=prev_words)
    sc.blk = BK.Blocking(sc.place, ppl, groups, sb, prev_end, shots_in, sc.dur, sc.lang, spec.get('sides'), **kw)
    blk = sc.blk
    gt = gaze_turns(sc, beats, sb, blk)
    if gt:
        sb['turns'] = [x for x in (sb.get('turns') or [])] + gt
        sc.blk = blk = BK.Blocking(sc.place, ppl, groups, sb, prev_end, shots_in, sc.dur, sc.lang, spec.get('sides'), **kw)
        sc.fixes.append(('blocking', 'B-GAZE', 'the facing the do names', '; '.join(
            '%s faces %s at %s s' % (x['who'], x['faces'] if isinstance(x['faces'], str) else '%s deg' % x['faces'], fmt_t(x['t']))
            for x in gt)))
    added = []
    for _ in range(4):
        # each added turn changes who faces whom later on, so the plan is read again until it holds
        tt = talk_turns(sc, beats, sb, blk)
        if not tt:
            break
        sb['turns'] = [x for x in (sb.get('turns') or [])] + tt
        added += tt
        sc.blk = blk = BK.Blocking(sc.place, ppl, groups, sb, prev_end, shots_in, sc.dur, sc.lang, spec.get('sides'), **kw)
    if added:
        sc.fixes.append(('blocking', 'B-BACKS', 'two people who speak to each other, back to back', '; '.join(
            '%s turns to face %s at %s s' % (x['who'], x['faces'], fmt_t(x['t'])) for x in added)))
    synth = {j for j, m in enumerate(sb.get('moves') or []) if isinstance(m, dict) and m.get('_synth')}
    tsyn = {j for j, m in enumerate(sb.get('turns') or []) if isinstance(m, dict) and m.get('_synth')}
    blk.findings = [f for f in blk.findings if not ((f['hint'].get('move') in synth and f['code'] in ('B-PLAN', 'B-FAST', 'B-MOVE'))
                                                    or (f['hint'].get('turn') in tsyn and f['code'] == 'B-PLAN'))]
    if not sc.place.get('setups'):
        # the auto set-ups: A = the card camera, B and C over the outer shoulders, D a side view
        cf = blk.card_facing
        sc.setups = {k: {'en': s['en'], 'zh': s['zh'], 'facing': round(BK.wrap180(s['facing'] - cf), 2), 'card': s['card'],
                         'auto': True, 'high': s.get('high'), 'synth': s.get('synth')} for k, s in blk.setups.items()}
        sc.setup_keys = list(sc.setups)
        sc.setup_near = {k: [] for k in sc.setup_keys}
        sc.fg_far = {k: [] for k in sc.setup_keys}
    elif blk.synth:
        # the set-ups the plan builds (the card's viewpoint, the high wide set-ups) join the bible's for this build
        cf = blk.card_facing
        sc.setups = dict(sc.setups)
        for k in blk.synth:
            s_ = blk.setups[k]
            sc.setups[k] = {'en': s_['en'], 'zh': s_['zh'], 'facing': round(BK.wrap180(s_['facing'] - cf), 2),
                            'card': s_['card'], 'auto': True, 'high': s_.get('high'), 'synth': s_.get('synth')}
        sc.setup_keys = list(sc.setups)
        sc.setup_near = dict(sc.setup_near, **{k: [] for k in blk.synth})
        sc.fg_far = dict(sc.fg_far, **{k: [] for k in blk.synth})
    pose_check(sc, beats, blk)


def opens_on_verb(clause):
    """2.3.0: an English clause with no subject of its own ("pulls out a stool and sits down"): it opens on a lower-case
    word that is no determiner, pronoun or subordinator, so it belongs to the person of the clause before."""
    m = re.match(r"\s*(?:(?:at\s+)?\d+(?:\.\d+)?\s*s\b\s*,?\s*)?(?:and\s+|then\s+)?([a-z][\w'-]*)", clause or '')
    if not m:
        return False
    w = m.group(1)      # a verb of the third person ("pulls out a stool"), never a noun that opens ("mist lies", "sand on")
    return w not in OPEN_NOT_VERB and len(w) > 3 and w.endswith('s') and not w.endswith('ss')


OPEN_NOT_VERB = {'the', 'a', 'an', 'his', 'her', 'their', 'its', 'this', 'that', 'these', 'those', 'one', 'two', 'both', 'all',
                 'each', 'every', 'some', 'no', 'where', 'which', 'who', 'whose', 'while', 'as', 'when', 'until', 'before',
                 'after', 'because', 'if', 'though', 'he', 'she', 'they', 'it', 'we', 'i', 'you', 'there', 'here', 'with',
                 'in', 'on', 'at', 'by', 'from', 'to', 'into', 'onto', 'over', 'under', 'behind', 'beside', 'across', 'far',
                 'high', 'low', 'only', 'even', 'still', 'not', 'nobody', 'everyone', 'someone', 'nothing', 'something'}


POSE_NAMES = {'sits': 'seated', 'stands': 'on their feet', 'kneels': 'kneeling', 'lies': 'lying', 'crouches': 'crouching',
              'leans': 'leaning', 'walks': 'walking'}


def pose_check(sc, beats, blk):
    """2.3.0 CHECK B-POSE: every person has one posture at every second (stands, sits, kneels, lies, walks); a posture
    the beat's own words give that the timeline contradicts is named: a change ("sits down") for someone already in
    that posture all through the beat, a state ("sits at the table") the timeline never holds in the beat."""
    people = [p for p in blk.tags if p in sc.people and not sc.is_animal(p)]
    if not people:
        return
    done = set()
    for b in beats:
        if b.get('opener_shot') or b.part:
            continue
        en = canon(b.get('do'))
        txt, zh = (en, False) if en and not RX['han'].search(en) else (b.do_z or '', True)
        if not txt:
            continue
        ts, te = float(b.ts), float(b.te)
        carry = b.who if b.who in people else None
        rx = POSE_ZH if zh else POSE_EN
        for cl in re.split(r'[;；。:：]|[.,，](?:\s|$)|\band then\b|\bthen\b', txt):
            m0 = re.match(r'\s*(?:(?:at\s+)?\d+(?:\.\d+)?\s*(?:s\b|秒时?)\s*,?\s*)?(@[A-Za-z0-9_]+)', cl)
            if m0 and m0.group(1) in people:
                carry = m0.group(1)
            for m in rx.finditer(cl):
                if pose_not_own(cl, m, zh):
                    continue
                key = POSE_KEYS[next(i for i, g in enumerate(m.groups()) if g)]
                who = verb_subject(sc, cl, m, people, carry)
                if who is None and zh and m0 and m0.group(1) in people:
                    who = m0.group(1)       # an object between ("拉开 @adaeze 身旁的椅子坐下") leaves the clause's own person
                if who is None and not zh and opens_on_verb(cl):
                    who = carry
                if who not in people or not blk.at(who, (ts + te) / 2.0)['present']:
                    continue
                ins = instants(cl[:m.start()]) or instants(cl)
                win = (ins[-1][0] - 0.6, ins[-1][0] + 1.2) if ins else (ts, te)
                win = (max(0.0, win[0]), min(float(sc.dur), win[1]))
                ss = [win[0] + (win[1] - win[0]) * u for u in (0.0, 0.2, 0.4, 0.6, 0.8, 0.999)]
                ps = [blk.pose_word(who, s) for s in ss]
                if pose_is_change(m, zh):
                    before = blk.pose_word(who, max(0.0, win[0] - 0.05))
                    if key != 'stands' and all(p == key for p in ps) and before == key:
                        msg = ('%s already %s at %s s, so "%s" repeats a posture the person holds; say what they do '
                               'seated (or give them the move that gets them up first)' %
                               (who, POSE_NAMES.get(key, key), fmt_t(win[0]), m.group(0).strip()))
                    elif key == 'stands' and all(p in ('stands', 'walks') for p in ps) and before in ('stands', 'walks'):
                        msg = '%s is already on their feet at %s s, so "%s" repeats it; set the posture they rise from (blocking.start pose)' % (
                            who, fmt_t(win[0]), m.group(0).strip())
                    else:
                        continue
                elif key not in ps and not (key == 'stands' and 'walks' in ps):
                    held = [p for p in dict.fromkeys(ps) if p]
                    msg = ('the words say %s is %s ("%s") in %s–%s s, the blocking has them %s; set the posture on the spec '
                           '(blocking.start pose, or the move\'s pose) or change the words' %
                           (who, POSE_NAMES.get(key, key), m.group(0).strip(), fmt_t(win[0]), fmt_t(win[1]),
                            ' then '.join(POSE_NAMES.get(p, p) for p in held) or 'absent'))
                else:
                    continue
                if (who, key, b.src) in done:
                    continue
                done.add((who, key, b.src))
                sc.checks.append(('beats[%d].do' % b.src, 'B-POSE', msg))


GAZE_EN = re.compile(r"\b(?:says?|said|saying|speaks?|speaking|talks?|talking|whispers?|whispering|mutters?|muttering|asks?|"
                     r"asking|answers?|answering|looks?|looking|stares?|staring|gazes?|gazing|glances?|glancing|peers?|peering|"
                     r"turns?|turning|faces?|facing)\b(?:\s+(?:it|this|that|them|out|up|down|back|away|only|straight|hard|"
                     r"again|round|around|over|across|still))*\s+(?:to|at|toward|towards|into)\s+(@[\w-]+|the\s+[^,;.:!?@]+?)"
                     r"(?=\s*(?:[,;.:!?]|$)|\s+(?:and|while|as|with|then|until|when|before|after|without)\b)|"
                     r"\b(?:eyes|gaze)\s+(?:fixed\s+|locked\s+|still\s+)?(?:on|upon|at)\s+(@[\w-]+|the\s+[^,;.:!?@]+?)"
                     r"(?=\s*(?:[,;.:!?]|$)|\s+(?:and|while|as|with|then)\b)", re.I)
BACK_EN = re.compile(r"\b(?:his|her|their)\s+back\s+(?:turned\s+|is\s+)?(?:to|on|toward|towards)\s+(@[\w-]+|him|her|them)\b", re.I)
GAZE_ZH = re.compile(r'(?<!背)(?:对着|望着|看着|盯着|看向|望向|朝着|面向|目光落在|目光停在|眼睛盯着)\s*(@[\w-]+|[^，。；、,;.!?！？\s@]{1,12})')
BACK_ZH = re.compile(r'背对着?\s*(@[\w-]+|他们|他|她)')
GAZE_ZH_TAIL = re.compile(r'(?:说话|开口|大喊|低语|发呆|出神|身上|说|喊|看|上|回答|答话|问|笑|点头|摇头)+$')
GAZE_ZH_CUT = re.compile(r'(?:回答|答道|说道|问道|开口|低声|轻声|慢慢|时|[一-鿿](?=了|着))')   # a verb + 了/着 ends it     # 4.0.2: the target ends before a verb


def gaze_parse(do_c, do_z):
    """the gaze or facing target the beat's own words name — ('person', tag), ('text', words), ('phone',
    None) or None, per language — and the person the back is turned to (a tag, or 'PRON' for him/her/them)."""
    out = {'en': None, 'zh': None, 'back': None}
    en = do_c if do_c and not RX['han'].search(do_c) else ''
    if en:
        m = GAZE_EN.search(en)
        if m:
            v = (m.group(1) or m.group(2) or '').strip()
            out['en'] = ('phone', None) if re.search(r'\bphone\b', v, re.I) else (('person', v) if v.startswith('@') else ('text', v))
        bk = BACK_EN.search(en)
        if bk:
            out['back'] = bk.group(1) if bk.group(1).startswith('@') else 'PRON'
    if do_z:
        m = GAZE_ZH.search(do_z)
        if m:
            v = GAZE_ZH_TAIL.sub('', GAZE_ZH_CUT.split(m.group(1).strip())[0])
            nxt = re.match(r'\s*(@[\w-]+)', do_z[m.end():])
            if nxt and (v.endswith('的') or not v):
                v = nxt.group(1)        # "看着站在跳板旁的 @x" looks at @x
            v = re.sub(r'(?:[一-鿿]{0,2}([一-鿿])\1地|的)$', '', v)
            if v:
                out['zh'] = ('phone', None) if '电话' in v or '手机' in v else (('person', v) if v.startswith('@') else ('text', v))
        bk = BACK_ZH.search(do_z)
        if bk and not out['back']:
            out['back'] = bk.group(1) if bk.group(1).startswith('@') else 'PRON'
    return out


def gaze_back(b):
    """The person the beat's own words turn the back to (him/her/them = the beat's partner)."""
    g = getattr(b, 'gz', None) or {}
    bk = g.get('back')
    return (b.get('with') if bk == 'PRON' else bk) or None


def gaze_turns(sc, beats, sb, blk):
    """a beat whose words face its person to a mark or spot of the plan, to another person, or with the back to
    someone, and whose blocking gives that person no turn or move in its window, gets that turn at the beat's start
    (the START/END and WHERE lines then agree with the do). The writer's own turns, moves and start facing win."""
    out = []
    own = [x for x in (sb.get('turns') or []) + (sb.get('moves') or []) if isinstance(x, dict)]
    st = sb.get('start') if isinstance(sb.get('start'), dict) else {}
    for b in beats:
        if b.get('_auto') or b.part or not b.who or b.who not in blk.tags:
            continue
        g = getattr(b, 'gz', None) or {}
        who, t = b.who, float(b.ts)
        if any(x.get('who') == who and t - 0.01 <= float(x.get('t', x.get('t0', -1)) or 0) < b.te for x in own):
            continue
        if t < 0.01 and isinstance(st.get(who), dict) and st[who].get('faces') is not None:
            continue
        if not blk.at(who, t)['present']:
            continue
        if blk.pose(who, t) in ('sits', 'lies', 'kneels', 'crouches'):
            continue        # a seated or lying person turns the head, never the body (as B-BACKS)
        face = None
        ge = g.get('en') or ()
        gzh = g.get('zh') or ()
        if any(x and x[0] == 'text' and re.search(r'mirror|reflection|镜子|镜中|倒影', x[1] or '', re.I) for x in (ge, gzh)):
            continue        # a look into a mirror is a look, not a body turn
        # 2.2.0: a look turns the body only to a thing of the place or a spot of this scene named whole (never a spot
        # of another scene, never one word of a spot's name)
        if ge and ge[0] == 'text':
            face = blk._match_place(ge[1], scene_only=True, loose=False)
        elif not ge and gzh and gzh[0] == 'text':
            face = blk._match_place_zh(gzh[1], scene_only=True, loose=False)
        tgt = (ge or gzh or (None, None))
        if face is None and tgt[0] == 'person' and tgt[1] != b.get('with') and tgt[1] in blk.tags and blk.at(tgt[1], t)['present']:
            face = tgt[1]
        back = gaze_back(b)
        if face is None and back and back in blk.tags and blk.at(back, t)['present']:
            me, them = blk.at(who, t)['xy'], blk.at(back, t)['xy']
            if me and them and BK.dist(me, them) > 0.2:
                face = round(BK.wrap180(BK.bearing(BK.sub(me, them)) - blk.card_facing), 1)
        if face is not None:
            out.append({'who': who, 'faces': face, 't': round(t, 2), '_synth': True})
    return out


EXIT_EN = re.compile(r"\b(?:is gone|goes out|exits\b|heads out|storms out|slips out|leaves (?:the room|the place|through|by the)"
                     r"|(?:walks|steps|goes|runs|hurries) out (?:through|the door|and|into the night|into the street)"
                     r"|walks away (?:to|through) the [\w\s-]{0,30}?(?:door|gate|exit|stairs?|stairway|hatch))", re.I)
EXIT_ZH = re.compile(r'走出去了?|离开了?(?:这里|房间|店里|屋子)|出去了|消失在门外|从[^，。；]{1,12}出去')


def verb_subject(sc, clause, m, present, default):
    """The person a verb match belongs to: a tag, name or pronoun just before it (adverbs and 'and' skipped), else the
    beat's own person when the clause opens on the verb; None when another noun is the subject ("sweat leaves the glove")."""
    before = clause[:m.start()]
    if RX['han'].search(m.group(0)):
        refs = person_refs(sc, before, present)
        if refs and len(before) - refs[-1][0] <= 6:
            return refs[-1][1]
        # a Chinese sentence that opens on one person keeps that subject across its commas
        if refs and len({r[1] for r in refs}) == 1 and re.fullmatch(r'\s*(?:\d+(?:\.\d+)?秒时?，?)?\s*', before[:refs[0][0]]):
            return refs[0][1]
        return default if not before.strip() or re.fullmatch(r'\s*(?:\d+(?:\.\d+)?秒时?)?\s*', before) else None
    toks = re.findall(r"[@\w'’-]+", before)
    # a person right before the verb is its subject ("... and @ada goes out")
    jj = len(toks) - 1
    while jj >= 0 and toks[jj].lower().endswith('ly'):
        jj -= 1
    if jj >= 0 and toks[jj].startswith('@'):
        r0 = person_refs(sc, toks[jj], present)
        if r0:
            return r0[0][1]
    j = len(toks) - 1
    while j >= 0 and (toks[j].lower() in V_SKIP or toks[j].lower().endswith('ly')):
        j -= 1
    if j < 0 or (j >= 1 and toks[j - 1].lower() == 'at' and re.fullmatch(r'\d+(?:\.\d+)?s?', toks[j])):
        return default
    # a clause that opens on a person is that person's, the coordinated verbs included ("@teo turns his back on @ines
    # and walks away": the one who walks away is @teo, not the object @ines)
    k0 = 0
    while k0 < len(toks) and (toks[k0].lower() in ('at', 'then', 'and', 'now') or re.fullmatch(r'\d+(?:\.\d+)?s?', toks[k0])):
        k0 += 1
    if k0 < len(toks):
        first = person_refs(sc, toks[k0], present)
        if first and (toks[k0].startswith('@') or toks[k0].lower() in V_PRON or toks[k0][:1].isupper()):
            return first[0][1]
    tail = ' '.join(toks[max(0, j - 3):j + 1])
    refs = person_refs(sc, tail, present)
    if refs and tail.endswith(tail[refs[-1][0]:].split()[0]) or (refs and toks[j].lower() in V_PRON | {'@' + toks[j].lstrip('@')}):
        return refs[-1][1]
    if refs and toks[j].lower().lstrip('@') in [r[1].lstrip('@').lower() for r in refs]:
        return refs[-1][1]
    return None


def synth_exits(sc, beats, sb):
    """presence from the beats when the spec's `blocking` gives no move for it: a person whose exit beat
    (type exit, or walks out / leaves / is gone) has no move of theirs is sent out of the place over that beat, through
    the exit mark the words name (else the nearest exit mark of the plan, else out past the nearer side of the card's
    view); from the end of that beat they are in no shot. Each added move is a NOTE."""
    plan = sc.place.get('plan') if isinstance(sc.place.get('plan'), dict) else {}
    marks = plan.get('marks') if isinstance(plan.get('marks'), dict) else {}
    exits = [k for k, m in marks.items() if isinstance(m, dict) and m.get('exit')]
    moves = sb.setdefault('moves', [])
    own = {m.get('who') for m in moves if isinstance(m, dict)}
    start = sb.get('start') if isinstance(sb.get('start'), dict) else {}
    gone = set()
    for b in beats:
        if b.part:
            continue
        cands = []
        for text, rx in ((b.do_c or '', EXIT_EN), (b.do_z or '', EXIT_ZH)):
            # a sentence keeps its subject across its commas ("…走回双扇门，出去了" is @ada's)
            for clause in re.split(r'(?<!\d)[.](?!\d)|[;:!?；。：！？]', text):
                m = rx.search(clause)
                if not m:
                    continue
                who_ = verb_subject(sc, clause, m, [p for p in dict.fromkeys([b.who] + sc.cast + sc.extras) if p in sc.people], b.who)
                if who_:
                    cands.append((who_, clause[m.start():].lower()))
        for who, after in cands:
            if not who or who in own or who in gone or who not in sc.people or sc.P(who).get('kind') == 'group':
                continue
            to = None
            for k in exits:
                nm = canon({'en': marks[k].get('en'), 'zh': marks[k].get('zh')}).lower()
                zh = T({'zh': marks[k].get('zh')}, 'zh')
                key_words = [w for w in re.findall(r'[a-z]+', nm) if w not in ('the', 'a', 'an', 'of', 'room')]
                if (key_words and all(w in after for w in key_words[-2:])) or (zh and zh in after):
                    to = k
                    break
            mv = {'who': who, 't0': float(b.ts), 't1': float(max(b.ts + 0.5, b.te - 0.5)), 'exit': True, '_synth': True}
            if to:
                mv['to'] = to
            else:
                mv['to'] = None     # filled by blk_exit_xy once the start is known
            moves.append(mv)
            gone.add(who)
            sc.fixes.append(('shot %d' % (b.i + 1), 'B-PROPOSE', 'an exit in the beat\'s words (%s), no move in blocking.moves' % who,
                             'a move out of the place at %s–%s s%s' % (fmt_t(mv['t0']), fmt_t(mv['t1']), (' through %s' % to) if to else '')))


# ---------------------------------------------------------------- 4.0: the acting module wired in

# ---------------------------------------------------------------- 4.0.2: one time table for the acting items
# The acting items of a beat (by, leak, lands, the turn and its second) print their own seconds in ACTION, in the SHOT
# LIST row and in WHO PLAYS WHAT. 4.0 moved them only with the cut margin (shift_events); a line moved into its shot, an
# event moved inside its shot and a speech act all kept the written second ("at 5 s she asks it" over "4–8 s · @grace
# says", A2 T05; "at 16.5 s she looks up" printed in the 17–20 s shot, T22).

SPEECH_ACT_EN = re.compile(r"(?<!\bnot )(?<!n't )(?<!\ban )(?<!\bthe )(?<!\bno )\b(?:says?|saying|speaks?|speaking|asks?|asking|"
                           r"answers?|answering|repl(?:y|ies|ying)|whispers?|whispering|mutters?|calls?|tells?|names?|cuts? in)\b", re.I)
SPEECH_ACT_ZH = re.compile(r'(?<![没不])(?<!没有)(?:说|问|回答|开口|插话|插嘴|喊|叫出)(?!完)')     # 问完 / 说完: the line's end


def detect_items(v):
    """The texts of a field the time detectors read: the English when the field has it (one decision for both builds,
    as the dup test), else every text."""
    its = act_items(v)
    en = [(k, x) for k, x in its if k == 'en' or (k is None and not RX['han'].search(x))]
    return en or its


def act_items(v):
    """[(key, text)] of an acting field: a str, {en, zh, text}, or a leak {who, text: {en, zh}}."""
    if isinstance(v, str):
        return [(None, v)]
    if isinstance(v, dict):
        out = []
        for k, x in v.items():
            if k in ('en', 'zh', 'text') and isinstance(x, str):
                out.append((k, x))
            elif k == 'text' and isinstance(x, dict):
                out += act_items(x)
        return out
    return []


def act_map(v, fn):
    """The field with fn applied to each of its texts (a str, {en, zh, text}, or a leak {who, text: {en, zh}})."""
    if isinstance(v, str):
        return fn(v)
    if isinstance(v, dict):
        return {k: (fn(x) if k in ('en', 'zh', 'text') and isinstance(x, str) else
                    (act_map(x, fn) if k == 'text' and isinstance(x, dict) else x)) for k, x in v.items()}
    return v


def set_instant(text, old, new):
    """text with every instant equal to old (±0.05 s, outside quotes) written as new."""
    if not isinstance(text, str) or abs(old - new) < 1e-6:
        return text
    prot = [(m.start(), m.end()) for m in QUOTE_SPANS.finditer(text)]
    for t, a, e in sorted(instants(text), key=lambda x: -x[1]):
        if abs(t - old) < 0.05 and not any(x <= a < y for x, y in prot):
            text = text[:a] + fmt_t(round(new, 1)) + text[_num_end(text, a):]
    return text


def act_second(v):
    """The first second an acting field names (either language), or None."""
    for _, x in act_items(v):
        ins = instants(x)
        if ins:
            return ins[0][0]
    return None


def speech_act_t(v, untimed=False):
    """The second of a speech act an acting field names ("at 5 s she asks it", "9秒时他马上回答"): its first instant
    when the words of that instant say, ask or answer (not "does not answer", not "an answer"), else None. untimed=True:
    -1.0 when the field names no second and its first clause is a speech act (a turn whose second is its `t`)."""
    for k, x in detect_items(v):
        zh = bool(RX['han'].search(x))
        for t, body in timed_clauses(x):
            cl = body[:24] if zh else first_clause(body)
            if (SPEECH_ACT_ZH if zh else SPEECH_ACT_EN).search(cl):
                return t
        if untimed and not instants(x):
            cl = x[:24] if zh else first_clause(x)
            if (SPEECH_ACT_ZH if zh else SPEECH_ACT_EN).search(cl):
                return -1.0
    return None


def plan_arrival(sc, v, actor, t0, t1):
    """an acting item that names an arrival at its first second ("at 11 s she steps into the
    doorway, stops") takes the plan's arrival of that person (the nearest within 2.5 s), as do does (arrive_align)."""
    blk = getattr(sc, 'blk', None)
    if not blk or not getattr(blk, 'moves', None):
        return t1
    for _, x in detect_items(v):
        arr = [a for a in arrivals(x, actor) if abs(a[0] - t0) < 0.05]
        if not arr:
            return t1
        subj = arr[0][2] or actor
        mv = [m for m in blk.moves if m.get('who') == subj and abs(float(m['t1']) - t0) <= 2.5]
        if mv:
            return round(float(min(mv, key=lambda m: abs(float(m['t1']) - t0))['t1']), 1)
        return t1
    return t1


def line_starts(sc, beats, vl, idx, actor):
    """The window starts of the lines (not V.O.) said in the shots idx: the actor's own, else those of the one speaker
    of these shots (a beat whose `by` describes its partner's line)."""
    own, spk = [], {}
    for ln in vl:
        if ln['beat'] not in idx or ln.get('vo'):
            continue
        sp = ln.get('who') or beats[ln['beat']].who
        spk.setdefault(sp, []).append(float(ln['a']))
        if sp == actor:
            own.append(float(ln['a']))
    if own:
        return own
    return list(spk.values())[0] if len(spk) == 1 else []


def speech_align(sc, beats):
    """a do clause that starts someone speaking ("at 4s she speaks", "4秒时她开口") is the start of
    that speaker's line: its second follows the line's resolved window (the cut margin moved the do, not the line).
    Each change goes to the shift map ('the speech act'); retime_beats writes it into do."""
    for b in beats:
        if not b.windows or not b.lines:
            continue
        texts = [x for _, x in detect_items(b.get('do'))]
        seen = set()
        for x in texts:
            zh = bool(RX['han'].search(x))
            for t, body in timed_clauses(x):
                cl = body[:24] if zh else first_clause(body)
                if not (SPEECH_ACT_ZH if zh else SPEECH_ACT_EN).search(cl) or t in seen:
                    continue
                m = re.match(r'\s*(@[A-Za-z0-9_]+|the_[a-z0-9_]+)', body)
                who = m.group(1) if m else b.who
                starts = [float(a) for (sp, line, how), (a, e), vo in
                          zip(b.lines, b.windows, (b.line_vo or [False] * len(b.lines)) + [False] * len(b.lines))
                          if not vo and (sp or b.who) == who]
                if not starts:
                    continue
                a = min(starts, key=lambda q: abs(q - t))
                if 0.05 <= abs(a - t) <= 2.0:
                    seen.add(t)
                    sc.tmap.append((b.i, float(t), float(a), 'the speech act'))


def act_time_table(sc, beats, vb, vl):
    """the acting items of each spec beat follow the clip's one time table: the shift map of the
    resolved times (a line moved into its shot, an event moved inside its shot, the cut margin of a later part of a split
    beat), and a speech act takes its line's first second ("at 5 s she asks it" -> the line's window start). The items
    are shared by every shot of the beat, so each change is written once for all of them; it goes to the shift map
    (WHO PLAYS WHAT and the SHOT LIST row read the same fields) and to the report (F-TIME)."""
    groups = {}
    for b, d in zip(beats, vb):
        groups.setdefault(b.src if isinstance(b.src, int) else ('i', b.i), []).append((b, d))
    tm = getattr(sc, 'tmap', None) or []
    for key, parts in groups.items():
        idx = {b.i for b, _ in parts}
        o = next((b for b, _ in parts if not b.part), parts[0][0])
        steps = [(f, t) for i, f, t, why in tm if i in idx and not (why == 'the cut margin' and i == o.i)]

        def follow(t):
            cur = t
            for f, to in steps:
                if abs(f - cur) < 0.05:
                    cur = to
            return cur
        # the part that carries the items (the 0.5 s opener carved out of the first beat carries none)
        d0 = next((d for _, d in parts if any(d.get(k) for k in ('by', 'leak', 'lands', 'turn'))), parts[0][1])
        new = {}
        for item in ('by', 'leak', 'lands'):
            v = d0.get(item)
            if not act_items(v):
                continue
            t0 = act_second(v)
            if t0 is None:
                continue
            t1 = follow(t0)
            if item == 'by':
                sa = speech_act_t(v)
                if sa is not None:
                    starts = line_starts(sc, beats, vl, idx, d0.get('who') or o.who)
                    if starts and abs(follow(sa) - starts[0]) >= 0.25:
                        t1 = starts[0] if abs(sa - t0) < 0.05 else t1
                if sa is None:      # a speech act keeps its line's second; an arrival takes the plan's
                    t1 = plan_arrival(sc, v, d0.get('who') or o.who, t0, t1)
            if abs(t1 - t0) >= 0.05:
                new[item] = act_map(v, lambda x, a=t0, z=t1: set_instant(x, a, z))
                sc.tmap.append((o.i, float(t0), float(round(t1, 1)), 'the acting item'))
                sc.fixes.append(('shot %d %s' % (o.i + 1, item), 'F-TIME', '%s s' % fmt_t(t0),
                                 '%s s (the seconds of the resolved times)' % fmt_t(round(t1, 1))))
        tn = d0.get('turn')
        if isinstance(tn, dict) and act_items(tn.get('by')):
            t0 = tn.get('t') if isinstance(tn.get('t'), (int, float)) and not isinstance(tn.get('t'), bool) else act_second(tn.get('by'))
            if t0 is not None:
                t1 = follow(float(t0))
                sa = speech_act_t(tn.get('by'), untimed=True)
                if sa is not None:
                    sa = float(t0) if sa < 0 else sa
                    starts = line_starts(sc, beats, vl, idx, d0.get('who') or o.who)
                    if starts and abs(follow(sa) - starts[0]) >= 0.25 and abs(sa - float(t0)) < 0.05:
                        t1 = starts[0]
                if sa is None:
                    t1 = plan_arrival(sc, tn.get('by'), d0.get('who') or o.who, float(t0), t1)
                if abs(t1 - float(t0)) >= 0.05:
                    tn2 = dict(tn)
                    tn2['by'] = act_map(tn.get('by'), lambda x, a=float(t0), z=t1: set_instant(x, a, z))
                    if isinstance(tn.get('t'), (int, float)) and not isinstance(tn.get('t'), bool):
                        tn2['t'] = round(t1, 1)
                    new['turn'] = tn2
                    sc.tmap.append((o.i, float(t0), float(round(t1, 1)), 'the acting item'))
                    sc.fixes.append(('shot %d turn' % (o.i + 1), 'F-TIME', '%s s' % fmt_t(float(t0)),
                                     '%s s (the seconds of the resolved times)' % fmt_t(round(t1, 1))))
        for b, d in parts:
            for item, v in new.items():
                if d.get(item) is not None:
                    d[item] = v


def act_inside(sc, beats, vb):
    """a timed acting item is printed in the shot that owns it (acting.own_events allows 0.5 s
    before and 0.25 s after the window); a second outside that shot moves inside it (0.5 s from its edge), so ACTION
    never names a second of another shot. Returns True when an item moved (own_events must run again)."""
    groups = {}
    for b, d in zip(beats, vb):
        groups.setdefault(b.src if isinstance(b.src, int) else ('i', b.i), []).append((b, d))
    moved = False
    for key, parts in groups.items():
        new = {}
        for item in ('by', 'turn', 'leak', 'lands'):
            owner = next(((b, d) for b, d in parts if (d.get('own') or {}).get(item)), None)
            if owner is None:
                continue
            v = next((d.get(item) for _, d in parts if d.get(item)), None)
            if item == 'turn':
                if not isinstance(v, dict):
                    continue
                t0 = v.get('t') if isinstance(v.get('t'), (int, float)) and not isinstance(v.get('t'), bool) else act_second(v.get('by'))
            else:
                t0 = act_second(v)
            if t0 is None:
                continue
            ts, te = float(owner[0].ts), float(owner[0].te)
            if ts - 1e-6 <= t0 < te - 1e-6:
                continue
            # the act at its own second is already written in the do of the shot that holds that second (carry_events
            # moved it there): the owner prints the task without the act, never the act a second time
            host = next((x for x in beats if float(x.ts) - 1e-6 <= t0 < float(x.te) - 1e-6), None)
            act_v = v.get('by') if item == 'turn' else v
            if host is not None and host is not owner[0] and host.get('do') and \
                    AC._overlap(act_v, host.get('do'), owner[1].get('names') or ()) >= AC.DUP:
                for b_, d_ in parts:
                    d_.setdefault('elsewhere', [])
                    if item not in d_['elsewhere']:
                        d_['elsewhere'].append(item)
                continue
            t1 = (ts + te) / 2.0 if te - ts < 1.0 else min(max(t0, ts + 0.5), te - 0.5)
            t1 = round(t1, 1)
            if item == 'turn':
                tn2 = dict(v)
                tn2['by'] = act_map(v.get('by'), lambda x, a=float(t0), z=t1: set_instant(x, a, z))
                if isinstance(v.get('t'), (int, float)) and not isinstance(v.get('t'), bool):
                    tn2['t'] = t1
                new[item] = tn2
            else:
                new[item] = act_map(v, lambda x, a=float(t0), z=t1: set_instant(x, a, z))
            sc.tmap.append((owner[0].i, float(t0), float(t1), 'the act inside its shot'))
            sc.fixes.append(('shot %d %s' % (owner[0].i + 1, item), 'F-TIME', '%s s' % fmt_t(float(t0)),
                             '%s s, inside its shot (%s–%s s)' % (fmt_t(t1), fmt_t(ts), fmt_t(te))))
        for b, d in parts:
            for item, v in new.items():
                if d.get(item) is not None:
                    d[item] = v
                    moved = True
    return moved


def acting_view(sc, beats):
    """sc.av = the acting module's view of the clip (acting.py sc_view): the people with want/hides/voice/eyes, one
    beat per shot with the writer's own who/with/to and the 4.0 task fields (a split shot reads its source beat's), the
    lines with their resolved windows; acting.resolve_roles fills actor, target, listeners and the channels. QUESTIONs go
    to the report's questions, NOTEs to the notes. sc.av_line maps (shot, k) to its ledger line."""
    sc.av, sc.av_line = None, {}
    # face mode reads the beat tasks too (its acting cue keeps by, why, leak, turn and face)
    if sc.mode not in ('scene', 'face') or not beats:
        return
    L = lib()
    raw = [x for x in (sc.spec.get('beats') or []) if isinstance(x, dict)]
    part0 = {}
    for b in beats:
        if not b.part:
            part0.setdefault(b.src, b)
    vb = []
    for b in beats:
        o = part0.get(b.src, b)
        r = raw[b.src] if isinstance(b.src, int) and 0 <= b.src < len(raw) else {}
        d = {k: o.get(k) for k in ('to', 'wants', 'against', 'by', 'why', 'leak', 'turn', 'lands', 'listens', 'peak', 'feel',
                                    'how', 'face')}
        if b.part and (b.get('_opener_shot') or b.get('_emerge_shot') or b.get('_lsplit')):
            d.update(by=None, wants=None, leak=None, lands=None, turn=None, listens=None, peak=None)
        d['do'] = b.get('do')
        d['line_hows'] = [(sp, how) for sp, line, how in (b.lines or [])]     # a delivery that aims the line names a gaze
        d.update(i=b.i, src=b.src, ts=float(b.ts), te=float(b.te), type=b.type,
                 who=r.get('who') if isinstance(r.get('who'), str) else (b.who if b.part else None))
        d['with'] = r.get('with') if isinstance(r.get('with'), str) else None
        if b.part and (b.get('_lsplit') or b.get('_emerge_shot')):
            d['who'], d['with'] = b.who, b.raw_with      # a split part acts as its own speaker / emerging person
        if isinstance(d.get('turn'), dict) and o.akeys:
            d['turn'] = dict(d['turn'])
            if not isinstance(d['turn'].get('t'), (int, float)):
                d['turn']['t'] = o.akeys[-1]
        vb.append(d)
    vl, n = [], 0
    for b in beats:
        for k, ((sp, line, how), (a, e)) in enumerate(zip(b.lines, b.windows)):
            n += 1
            vo = bool((b.line_vo or [False] * len(b.lines))[k])
            lg = line_lang(sc, sp, line)
            ln = {'n': n, 'beat': b.i, 'shot': b.i + 1, 'who': (b.line_raw or [None] * len(b.lines))[k], 'words': line,
                  'label': speaker_label(sc, sp),       # LINES names the speaker ACTION names
                  'a': a, 'b': e, 'vo': vo, 'how': how, 'how_default': {lg_: type_how(sc, b, sp, lg_) for lg_ in ('en', 'zh')},
                  'lang': {'en': lg, 'zh': L['delivery']['languages'].get(lg, lg)}}
            if vo:
                ln['shots'] = [x.i + 1 for x in beats if x.ts < e and x.te > a] or [b.i + 1]
            vl.append(ln)
            sc.av_line[(b.i, k)] = ln
    want = sc.spec.get('want') if isinstance(sc.spec.get('want'), dict) else {}
    hides = sc.spec.get('hides') if isinstance(sc.spec.get('hides'), dict) else {}
    plays = sc.spec.get('plays') if isinstance(sc.spec.get('plays'), dict) else {}
    people = {}
    far = {f['who'] for f in sc.far}
    for p in [x for x in ref_order(sc, beats) if x not in far] + [x for x in sc.cast + sc.extras]:
        if p in people or p not in sc.people:
            continue
        P = sc.P(p)
        kind = 'animal' if sc.is_animal(p) else ('group' if P.get('kind') == 'group' or people_count(sc, p)[0] > 1 else 'person')
        people[p] = {'name': P.get('name') or p.lstrip('@').replace('_', ' '), 'pronoun': P.get('pronoun'), 'kind': kind,
                     'want': want.get(p), 'hides': hides.get(p), 'plays': plays.get(p) or P.get('plays'),
                     'voice': R6.voice(sc, p) if R6.speech() else P.get('voice'),
                     'eyes': ({'en': canon(P.get('eyes')), 'zh': eyes_text(sc, p)} if sc.lang == 'zh' and P.get('eyes')
                              else P.get('eyes')), 'inert': p in sc.inert}
    act_time_table(sc, beats, vb, vl)       # the items follow the resolved times
    if sc.blk:
        # the blocking turn's target at the beat's key time (a turn of the actor inside the shot, the
        # person they face after it)
        for d, b in zip(vb, beats):
            w = d.get('who') or b.who
            if w not in sc.blk.tags:
                continue
            key = b.key if isinstance(b.key, (int, float)) and float(b.ts) <= b.key < float(b.te) else None
            turns = [k for k in sc.blk.kf.get(w, []) if k['kind'] == 'turn' and float(b.ts) - 0.01 <= k['t0'] < float(b.te)]
            if key is not None:
                turns = [k for k in turns if k['t0'] <= key + 0.01] or turns
            if turns:
                t = turns[-1]['t0'] + 0.01
            else:
                # no turn inside the shot: the facing the last turn before it left (the look that carries over a cut)
                t = key if key is not None else (float(b.ts) + float(b.te)) / 2.0
                if not any(k['kind'] == 'turn' and k['t0'] <= t for k in sc.blk.kf.get(w, [])):
                    continue
            fw = sc.blk._face_words(w, t)
            if fw in sc.blk.tags and fw != w and sc.blk.at(fw, t)['present']:
                d['turn_to'] = fw
    notes = []
    AC.resolve_roles(vb, people, sc.blk.present if sc.blk else None, vl, notes)
    if act_inside(sc, beats, vb):           # every printed second inside the shot that prints it
        AC.own_events(vb)
    sc.av = {'people': people, 'beats': vb, 'lines': vl}
    for nt in notes:
        if nt['kind'] == 'QUESTION':
            sc.asks.append((nt['msg'], 'built without that answer: no task line for that beat'))
        else:
            sc.fixes.append((nt.get('field') or 'shot %s' % nt.get('shot'), nt['code'], 'acting', nt['msg']))
    # the turn's verb comes first
    for d in vb:
        tn = d.get('turn')
        if not isinstance(tn, dict) or not tn.get('by') or d.get('src') in [x.get('src') for x in vb[:vb.index(d)]]:
            continue
        for lg in ('en', 'zh'):
            tx = T(tn['by'], lg) if isinstance(tn['by'], dict) else (tn['by'] if lg == ('zh' if RX['han'].search(tn['by']) else 'en') else '')
            if not tx:
                continue
            body = re.sub(r'^\s*(?:at\s*)?\d+(?:\.\d+)?\s*(?:s|秒时?)\s*,?\s*', '', tx)
            m = prep_at_head(body, lg)
            if m:
                sc.checks.append(('shot %d' % (d['i'] + 1), 'F-PEAK', 'the turn opens on a preparation verb ("%s"); write the main '
                                  'verb first (the model plays the first verb)' % m.group(0)))
                break


def leak_checks(sc):
    """a leak promised at a second (WHO PLAYS WHAT) whose shot's frame does not hold its owner
    is a CHECK naming the fix (the acting cue prints a leak only where the frame holds its owner)."""
    if sc.mode != 'scene' or not sc.blk or 'F-ACT' in sc.keep:
        return
    for b in sc.beats:
        for w in leak_owners(sc, b):
            if in_frame(sc, b, w) is False:
                sc.checks.append(('shot %d' % (b.i + 1), 'F-LEAK', fill(lib()['p402']['leak_check'], who=w, n=b.i + 1)))


def acting_checks(sc):
    """The acting advice (F-TASK ... F-RELEASE), after the solver (the frame of each shot is known); printed under FIX
    BEFORE DELIVERING, grouped by code when one code fires on more than three shots."""
    av = getattr(sc, 'av', None)
    if not av or 'F-ACT' in sc.keep:
        return
    ANG = dict(lib()['angles'], **lib()['angles_forced'])
    for d, b in zip(av['beats'], sc.beats):
        d['in_frame'] = frame_present(sc, b, ANG[b.angle])
        d['opener'] = b.angle == 'opener'       # no F-TASK / F-TO on the opener (a service shot)
        if spectacle_shot(sc, b):
            d['spectacle'] = True       # 2.4.2: a fall, a crash, a splash of a fight asks no task (F-TASK)
    found = AC.checks(sc.spec, av['beats'], 'en', av['people'])
    by_code = {}
    for f in found:
        by_code.setdefault(f['code'], []).append(f)
    sc.acting_findings = found
    for code, fs in by_code.items():
        if len(fs) > 3:
            shots = sorted({f['shot'] for f in fs if f['shot']})
            sc.checks.append(('shots ' + ', '.join(map(str, shots)) if shots else fs[0]['field'], code,
                              '%s (and %d more like it)' % (fs[0]['msg'], len(fs) - 1)))
        else:
            for f in fs:
                sc.checks.append(('shot %d' % f['shot'] if f['shot'] else f['field'], code, f['msg']))


def _texts_of(node, path, out, skip=()):
    """every string leaf of a JSON node with its path (bilingual dicts read as both languages)."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in skip:
                continue
            _texts_of(v, '%s.%s' % (path, k) if path else str(k), out, skip)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _texts_of(v, '%s[%d]' % (path, i), out, skip)
    elif isinstance(node, str):
        out.append((re.sub(r'\.(?:en|zh)$', '', path), node))


def dur_check(sc):
    """2.0.2: a generation holds up to 30 s (a connected scene; 15 s for a hard beat). A longer `dur` builds as asked,
    with a CHECK F-DUR that says where to split."""
    try:
        d = float(sc.dur or 0)
    except (TypeError, ValueError):
        return
    if d > 30:
        sc.checks.append(('dur', 'F-DUR', '%s s in one generation, over the 30 s one generation holds (15 s for a hard beat): '
                          'built as asked; split it into parts of 30 s or less in a film folder, each part `continues` the one '
                          'before' % fmt_t(d)))


def rights_checks(sc):
    """2.0.2: house rule 4 and the drawable words on the spec itself. A person of the scene whose record (age, name,
    ref, anchor, costume, design) reads as under 18 is a CHECK F-ADULT (the build never rewrites a person); a brand or a
    trademark in any printed field (the spoken lines excepted) is a CHECK F-BRAND."""
    R = lib().get('rights')
    if not R:
        return
    mi_en, mi_zh = re.compile(R['minor_en'], re.I), re.compile(R['minor_zh'])
    br_en, br_zh = re.compile(R['brands_en']), re.compile(R['brands_zh'])     # case-sensitive: an apple is fruit
    for tag in dict.fromkeys(list(sc.cast) + list(sc.extras)):
        P = sc.people.get(tag)
        if not isinstance(P, dict) or sc.is_animal(tag) or P.get('kind') == 'animal':
            continue
        hit = None
        age = P.get('age')
        if isinstance(age, (int, float)) and not isinstance(age, bool) and age < 18:
            hit = ('people.%s.age' % tag, str(age))
        for k in ('age', 'name', 'ref', 'anchor', 'costume', 'design'):
            if hit:
                break
            v = P.get(k)
            for lg, rx in (('en', mi_en), ('zh', mi_zh)):
                tx = v.get(lg) if isinstance(v, dict) else (v if isinstance(v, str) else '')
                m = rx.search(tx or '')
                if m:
                    hit = ('people.%s.%s' % (tag, k), m.group(0))
                    break
        if hit:
            sc.checks.append((hit[0], 'F-ADULT', fill(R['adult_msg'], field=hit[0], word=hit[1], tag=tag)))
    texts = []
    _texts_of({k: v for k, v in sc.spec.items() if k not in ('people', 'things', 'bible', 'id', 'cast', 'elements')}, '', texts,
              skip=('say', 'line', 'lines', 'card', 'sheet', 'tag', 'vo'))
    for tag in dict.fromkeys(list(sc.cast) + list(sc.extras)):
        _texts_of(sc.people.get(tag) or {}, 'people.%s' % tag, texts, skip=('sheet', 'voice', 'speech'))
    for key, th in (sc.things or {}).items():
        _texts_of(th or {}, 'things.%s' % key, texts, skip=('sheet',))
    seen = set()
    for path, tx in texts:
        for rx in (br_en, br_zh):
            for m in rx.finditer(tx):
                w = m.group(0)
                if w.lower() in seen:
                    continue
                seen.add(w.lower())
                sc.checks.append((path, 'F-BRAND', fill(R['brand_msg'], field=path, word=w)))


def moves_in_shot(sc, b, who=None):
    """the blocking moves that run during shot b (of one person, or of anyone when who is None)"""
    blk = sc.blk
    if not blk or getattr(b, 'ts', None) is None or getattr(b, 'te', None) is None:
        return []
    t0, t1 = float(b.ts), float(b.te)
    return [m for m in (getattr(blk, 'moves', None) or []) if (who is None or m.get('who') == who) and
            float(m['t0']) < t1 - 0.05 and float(m['t1']) > t0 + 0.05]


def _mark_dist(m, xy):
    """metres from a point to a mark of the plan (a point, a wall or row line, a table box)"""
    if m.get('kind') == 'box':
        lo, hi = m['pts']
        dx = max(lo[0] - xy[0], 0.0, xy[0] - hi[0])
        dy = max(lo[1] - xy[1], 0.0, xy[1] - hi[1])
        return (dx * dx + dy * dy) ** 0.5
    if m.get('kind') == 'line':
        a, c = m['pts']
        ab = BK.sub(c, a)
        L2 = BK.dot(ab, ab) or 1e-9
        u = max(0.0, min(1.0, BK.dot(BK.sub(xy, a), ab) / L2))
        return BK.dist(BK.add(a, BK.mul(ab, u)), xy)
    return max(0.0, BK.dist(m.get('c') or m['pts'][0], xy) - float(m.get('r') or 0) * 0.5)


def static_check(sc, beats):
    """1.3.0 B-STATIC: blocking with motive. A scene whose people stand on their marks and talk is flagged: a story beat
    with nobody moving, a turn played on the spot, a distance between the main pair that never changes, no thing of the
    place reached, nobody entering or leaving. Advice only (CHECK B-STATIC); the B-LIFE tip sums the blocking up."""
    blk = sc.blk
    S = BK.lib().get('static') or {}
    if not blk or not S or sc.mode != 'scene' or float(sc.dur or 0) < S.get('min_dur', 8):
        return
    genre = str((sc.spec or {}).get('genre') or '').lower()
    if genre in S.get('skip_genres', []) or (sc.spec or {}).get('fight'):
        return
    ppl = [t for t in (blk.people or []) if t in (blk.start or {})]
    story = [b for b in beats if not b.get('opener_shot') and getattr(b, 'ts', None) is not None]
    if not ppl or len(story) < S.get('min_story_beats', 2):
        return
    W = S['msg']
    # 2.0.2: a seated or lying scene (a dinner, a bed) and a scene inside a vehicle (a taxi, a bus) play in their seats
    sit = S.get('skip_poses') or []
    poses = []
    for t in ppl:
        t0 = blk._first_present(t, 0.0, float(sc.dur)) if hasattr(blk, '_first_present') else 0.0
        try:
            poses.append(blk.pose(t, float(t0 or 0.0)))
        except (TypeError, ValueError, KeyError):
            poses.append(None)
    if sit and poses and all(x in sit for x in poses):
        sc.tips.append('B-STATIC: everyone sits, lies or kneels at the start; the staging advice is left out')
        return
    pn = sc.place.get('name')
    if (S.get('vehicle_en') and re.search(S['vehicle_en'], canon(pn) if not RX['han'].search(canon(pn)) else '', re.I)) or \
            (S.get('vehicle_zh') and re.search(S['vehicle_zh'], T(pn, 'zh') or '')):
        sc.tips.append('B-STATIC: the place is inside a vehicle (%s); the staging advice is left out' % (canon(pn) or T(pn, 'zh')))
        return
    moves = list(getattr(blk, 'moves', None) or [])

    def mv_in(t0, t1):
        return [m for m in moves if float(m['t0']) < t1 - 0.05 and float(m['t1']) > t0 + 0.05]
    out = []
    still = [b for b in story if not mv_in(float(b.ts), float(b.te))]
    if still:
        out.append(('shot%s %s' % ('s' if len(still) > 1 else '', ', '.join(str(b.i + 1) for b in still)),
                    fill(W['still'], n=len(still), of=len(story))))
    # the turn (the tactic change) or the peak gets a staging change
    for b in story:
        tn, t = b.get('turn'), None
        if isinstance(tn, dict) and tn.get('t') is not None:
            try:
                t = float(tn['t'])
            except (TypeError, ValueError):
                t = None
        if t is None and b.get('peak'):
            t = float(b.ts)
        if t is None:
            continue
        a_, b_ = max(0.0, t - S.get('turn_pre_s', 1.5)), max(float(b.te), t + S.get('turn_post_s', 2.0))
        if not mv_in(a_, b_):
            out.append(('shot %d' % (b.i + 1), fill(W['turn'], t=fmt_t(t), a=fmt_t(a_), b=fmt_t(min(b_, float(sc.dur))))))
        break
    # the distance between the main pair over the scene
    pair = [x for x in (getattr(blk, 'main', None) or []) if x in ppl][:2]
    if len(pair) < 2 and len(ppl) >= 2:
        pair = ppl[:2]
    ds = []
    if len(pair) == 2:
        for k in range(0, int(float(sc.dur) * 2) + 1):
            a, c = blk.at(pair[0], k / 2.0), blk.at(pair[1], k / 2.0)
            if a.get('present') and c.get('present') and a.get('xy') and c.get('xy'):
                ds.append(BK.dist(a['xy'], c['xy']))
        if len(ds) >= 4 and max(ds) - min(ds) < S.get('dist_change_m', 1.0):
            out.append(('blocking', fill(W['dist'], a=pair[0], b=pair[1], d='%.1f' % (sum(ds) / len(ds)),
                                         dd='%.1f' % (max(ds) - min(ds)))))
    # the things of the place reached by a move
    marks = {k: m for k, m in (getattr(blk, 'marks', None) or {}).items() if isinstance(m, dict) and m.get('pts')}
    reached = []
    for m in moves:
        for k in (m.get('mark1'), m.get('enter_mark'), m.get('exit_mark'), m.get('to') if isinstance(m.get('to'), str) else None):
            if k in marks and k not in reached:
                reached.append(k)
        p1 = m.get('p1')
        if p1:
            for k, mk in marks.items():
                if k not in reached and not mk.get('exit') and _mark_dist(mk, p1) <= S.get('landmark_m', 1.3):
                    reached.append(k)
    lm = [k for k in reached if not marks[k].get('exit')]
    need = S.get('min_landmarks_long', 2) if float(sc.dur) >= S.get('long_s', 20) else S.get('min_landmarks', 1)
    things = [k for k, mk in marks.items() if not mk.get('exit')]
    if things and len(lm) < need:
        names = [marks[k].get('en') or k for k in things if k not in lm][:4]
        out.append(('blocking', fill(W['marks'], names=', '.join(names))))
    exits = [k for k, mk in marks.items() if mk.get('exit')]
    ent = [m for m in moves if m.get('enter') or m.get('exit')]
    # 2.0.2: an exit is advice only when the story's own words have someone arrive or leave
    story_w = ' '.join(canon(b.get('do')) for b in story) + ' ' + canon((sc.spec.get('treatment') or {}).get('intent')) + \
        ' ' + canon(sc.spec.get('end'))
    story_z = ' '.join(T(b.get('do'), 'zh') for b in story) + T((sc.spec.get('treatment') or {}).get('intent'), 'zh')
    uses_exit = bool(re.search(S.get('exit_story_en') or '(?!)', story_w, re.I) or re.search(S.get('exit_story_zh') or '(?!)', story_z))
    if exits and not ent and uses_exit:
        out.append(('blocking', fill(W['enter'], names=', '.join(marks[k].get('en') or k
                                                                for k in exits[:3]))))
    for where, msg in out:
        sc.checks.append((where, 'B-STATIC', msg))
    tip = fill(W['tip'], moves=len(moves), s='' if len(moves) == 1 else 's', beats=len(story), still=len(still),
               pair=' and '.join(pair) if len(pair) == 2 else 'the people',
               d0='%.1f' % ds[0] if ds else '-', d1='%.1f' % ds[-1] if ds else '-',
               dmin='%.1f' % min(ds) if ds else '-', dmax='%.1f' % max(ds) if ds else '-',
               marks=', '.join(marks[k].get('en') or k for k in lm) or 'none', ent=len(ent))
    if tip not in sc.tips:
        sc.tips.append(tip)


def repartner(sc, beats):
    """the engine's partner of a beat with no `with` comes only from the
    people present in its window, and an alone or exit beat gets none."""
    blk = sc.blk
    if not blk:
        return
    for b in beats:
        if b.who is None:
            continue
        old = b['with']
        pres = [p for p in blk.present(b.ts, max(b.te, b.ts + 0.01)) if p in sc.people]
        if b.raw_with and (old in pres or old not in blk.tags):
            continue        # the writer's own partner, present in this shot
        if b.type in ('alone', 'exit'):
            new = None
        else:
            others = [p for p in pres if p != b.who]
            spk = [l[0] for l in b.lines if l[0] and l[0] != b.who and l[0] in pres]
            prev = beats[b.i - 1] if b.i else None
            prevw = prev.who if prev is not None and prev.who != b.who else None
            new = spk[0] if spk else (prevw if prevw in others else (others[0] if others else None))
        if new == old:
            continue
        b['with'] = new
        b.needs = set(b.needs) - {'near', 'pair', 'near_active'}
        if new:
            b.needs.add('near')
            if b.type in ('intimate', 'talk', 'confront', 'comic', 'listen', 'walk_talk'):
                b.needs.add('pair')
            if b.type in ('talk', 'walk_talk', 'confront', 'intimate') or any(l[0] == new for l in b.lines):
                b.needs.add('near_active')
        elif b.type == 'listen' and not b.type_given:
            b.type = 'alone'
        if old and old not in pres:
            sc.fixes.append(('shot %d' % (b.i + 1), 'B-GHOST', 'with %s (not in the place at %s–%s s)' % (old, fmt_t(b.ts), fmt_t(b.te)),
                             'with %s' % (new or 'nobody')))


def osfix(sc, text, where):
    """F-OWNSIDE on a free text: "on his left", "@b 's right" and 在X的左边 become side-free place words; the
    screen side comes from the computed order. Each rewrite is a NOTE."""
    if not isinstance(text, str) or not text or not sc.blk:
        return text
    lg = 'zh' if RX['han'].search(text) else 'en'
    new, notes = BK.own_side_fix(text, lg, sc.blk.names or sc.blk.tags)
    for n in notes:
        sc.fixes.append((where, 'F-OWNSIDE', n['from'], n['to']))
    return new


def own_side_beats(sc, beats):
    """F-OWNSIDE on every beat's `do` (both languages) before anything is rendered."""
    for b in beats:
        src = b.get('do')
        if not src:
            continue
        wh = 'shot %d do' % (b.i + 1)
        new = {k: osfix(sc, v, wh) for k, v in src.items()} if isinstance(src, dict) else osfix(sc, src, wh)
        if new != src:
            b['do'] = new
            b.do_c = canon(new)
            b.do_z = T(new, 'zh') if isinstance(new, dict) else (b.do_c if RX['han'].search(b.do_c) else '')


def arm_owner(sc, b):
    """the person whose arm the beat's own words stretch out (holds out, reaches, points, offers, 伸出, 递):
    the person the clause names before the verb, else the beat's own person. None without such a verb."""
    present = [p for p in dict.fromkeys([b.who, b['with']] + list(sc.cast)) if p and p in sc.people and not sc.is_animal(p)]
    for text, rx in ((b.do_c or '', ARM_EN), (b.do_z or '', ARM_ZH)):
        for clause in re.split(r'[,;.:!?，；。：！？]', text):
            m = rx.search(clause)
            if not m:
                continue
            refs = person_refs(sc, clause[:m.start()], present)
            return refs[-1][1] if refs else (b.who if b.who in present else None)
    return None


def frame_on(sc, b):
    """2.4.2: the person shot b frames when it is not the beat's own person: `force.on` (`_on`), else in a fight shot a
    blow at close or tight (its size, else its forced size; the peak) frames the one it lands on (`_hit_on`), and a blow
    at chest too unless the shot before or after is on that same face (`_hit_on_chest`, hit_on_plan: two shots in a
    row on one face play as a reverse); else None."""
    if b.get('_on'):
        return b['_on']
    if b.get('_hit_on'):
        z = b.size or (b.force or {}).get('size')
        if z in ('close', 'tight') or (z == 'chest' and b.get('_hit_on_chest')):
            return b['_hit_on']
    return None


def _face_guess(b, prev_face=None):
    """2.4.2: (whose face shot b will frame, True when its size can be a face shot) before the solver: force.on, a blow
    forced close or tight (or the peak) on its target, else the beat's own person; a forced full, wide or insert is no
    face shot."""
    fz = (b.force or {}).get('size')
    face = fz not in ('full', 'wide', 'insert') and b.angle != 'opener' and not b.get('opener_shot')
    if b.get('_on'):
        return b['_on'], face
    if b.get('_hit_on') and (fz in ('close', 'tight') or (not fz and b.get('peak'))):
        return b['_hit_on'], face
    return (prev_face if prev_face is not None else b.who), face


def hit_on_plan(sc, beats):
    """2.4.2: which fight blows at chest frame their target (`_hit_on_chest`), in shot order: not when the shot before
    (as decided) or the shot after (as guessed, _face_guess) is a face shot on that same person."""
    prev = None
    for k, b in enumerate(beats):
        if b.get('_hit_on') and not b.get('_on'):
            r = b['_hit_on']
            nxt = beats[k + 1] if k + 1 < len(beats) else None
            nf = _face_guess(nxt) if nxt is not None else (None, False)
            pf = prev if prev is not None else (None, False)
            b['_hit_on_chest'] = not ((pf[0] == r and pf[1]) or (nf[0] == r and nf[1]))
            fz = (b.force or {}).get('size')
            face = fz not in ('full', 'wide', 'insert')
            if fz in ('close', 'tight') or (not fz and b.get('peak')) or (fz == 'chest' and b['_hit_on_chest']):
                prev = (r, face)
            elif not fz and b['_hit_on_chest']:
                prev = (None, face)     # the size is the solver's: either face
            else:
                prev = (b.who, face)
        else:
            prev = _face_guess(b)


def on_swapped(sc, b):
    """2.4.2: True when shot b frames someone else than its beat's own person by force.on (frame_on)."""
    on = frame_on(sc, b)
    return bool(on and on != b.who)


def refresh_on(sc, b):
    """2.4.2: after a size is set, the frame's subject follows frame_on (a blow tightened to chest frames its target)."""
    if (b.get('_hit_on') or b.get('_on')) and b.angle:
        fw, fn = frame_pair(sc, b, b.angle)
        if fw != b.get('fwho'):
            b.fwho, b.fnear = fw, fn


def frame_pair(sc, b, a=None):
    """(the frame's subject, its partner) for angle a: along_arm stands behind the arm's owner and looks at the other
    person, so when the beat's own person holds the arm out the subject of the frame is the partner. 2.4.2: `force.on`
    (else a fight blow at chest or closer, its target) is the subject; the beat's own person is then its partner."""
    a = a or b.angle
    on = frame_on(sc, b)
    if on and on != b.who:
        return on, (b.who if b.who else b['with'])
    if a == 'along_arm' and b['with'] and b.get('arm_owner') == b.who:
        return b['with'], b.who
    return b.who, b['with']


def forced_angle_fix(sc, b, fa):
    """a forced angle the beat cannot carry becomes the nearest one that it can, with a NOTE:
    along_arm with no arm stretched out by either person -> over the shoulder; a POV with nothing to look at -> a
    three-quarter; a both-sharp two-shot in a tall frame -> two in depth (one near and soft, one sharp)."""
    if not fa or 'F-ANGLE' in sc.keep:
        return fa
    ANG = dict(lib()['angles'], **lib()['angles_forced'])
    new, why = None, ''
    if fa == 'along_arm' and not (b['with'] and b.get('arm_owner') in (b.who, b['with'])):
        new, why = 'ots', 'no arm is stretched out in the beat\'s own words (holds out, reaches, points, offers)'
    elif fa == 'pov' and not pov_target(sc, b):
        new, why = 'three_quarter', 'the POV has nothing to look at: no thing, no look in the beat\'s words, no `with`'
    elif sc.vertical and ANG.get(fa, {}).get('class') == 'two':
        new, why = 'depth_two', 'a tall frame holds two faces in depth, one near and soft, one sharp (both sharp side by side does not fit)'
        if sc.blk and not geo_angle_any(sc, b, 'depth_two'):
            # (r35b): the two stand side by side, so no set-up sees them in depth: over the shoulder holds both
            new, why = 'ots', 'a tall frame holds two people over a shoulder when they stand side by side (no depth between them for a two in depth)'
    if new:
        sc.fixes.append(('shot %d' % (b.i + 1), 'F-ANGLE', 'force.angle %s' % fa, '%s: %s' % (new, why)))
        return new
    return fa


def blk_shot(sc, b, a=None):
    """The shot as the blocking module reads it (normalised once per frame pair)."""
    fw, fn = frame_pair(sc, b, a)
    key = (fw, fn, b.ts, b.te, bool(b.get('cross_shot')))
    c = b.get('_bd')
    if c and c[0] == key:
        return c[1]
    d = sc.blk._nb({'i': b.i, 'ts': float(b.ts), 'te': float(b.te), 'who': fw, 'to': fn, 'thing': b.thing_key,
                    'type': b.type, 'cross': bool(b.get('cross_shot')), 'speak_t': speak_times(sc, b)}, b.i)
    b['_bd'] = (key, d)
    return d


def speak_times(sc, b):
    """{speaker: the middle of their first line window} for the on-screen lines of shot b; the
    shot's one sample second for a speaker (Blocking.where_t), so WHERE, the angle and B-SPEAKER read the same picture."""
    out = {}
    for (sp, line, how), (a, e), vo in zip(b.lines or [], b.windows or [], (b.line_vo or []) + [False] * len(b.lines or [])):
        who = sp or b.who
        if who and not vo and who not in out:
            out[who] = (float(a) + float(e)) / 2.0
    return out


def blk_mid(sc, b, tag):
    """The shot's one sample second for tag: Blocking.where_t, the second WHERE, the third and the
    placement read (the end of a move, the middle of an exit walk, else the middle), so the angle, the sees, the mark
    behind the face and the hand side read the same picture."""
    return sc.blk.where_t(tag, blk_shot(sc, b))


def hand_sees(sc, k, tag):
    """The hand-written view of a set-up for one person ('face'|'side'|'back'), or None when nothing is written for
    that person: the spec's `sees` per set-up wins over the bible set-up's own `sees`. A written view is an
    override of the computed one, with a NOTE once per set-up."""
    m = setup_sees(sc, k)
    if m is None or tag not in m:
        return None
    sc._sees_noted.add(k)
    return m[tag]


def sees_notes(sc, beats):
    """One NOTE per set-up a shot uses whose hand-written `sees` overrides the computed view."""
    if not sc.blk:
        return
    for k in [x for x in sc.setup_keys if x in sc._sees_noted and any(b.setup == x for b in beats)]:
        m = setup_sees(sc, k) or {}
        sc.fixes.append(('set-up %s sees' % k, 'F-SEES', 'the view computed from the plan',
                         'the hand-written sees (%s) kept as an override' % ', '.join('%s %s' % kv for kv in sorted(m.items()))))
        for b in beats:
            if b.setup == k:
                need, tag = vis_need(sc, b)
                if need and tag in m:
                    b.sees_override = True


def geo_ok(sc, b, k, a=None):
    """(ok, why): set-up k can shoot angle a of beat b by the plan: eligible (the camera side of the line, the subject
    inside the set-up's look) and the angle feasible for the positions. A hand-written view of the
    subject from that set-up overrides the computed face rule."""
    blk = sc.blk
    a = a or b.angle
    if not blk or k not in blk.setups or a in ('pov', 'opener'):
        return True, ''
    key = (b.i, k, a, frame_pair(sc, b, a), b.ts, b.te)
    if key in sc._geo:
        return sc._geo[key]
    bd = blk_shot(sc, b, a)
    ok, why = blk.eligible(bd, k)
    if ok:
        rule = BK.lib()['angle_rules'].get(a)
        if rule and not (rule in ('face', 'back', 'profile') and hand_sees(sc, k, bd['who']) is not None):
            ok, why = blk.angle_ok(bd, k, a)
    if ok and a == 'reflection' and blk.marks:
        # a reflection needs its mirror in this set-up's field (B-VIEW names it otherwise)
        mk = mirror_mark(sc, k)
        if mk and blk._mark_visible(mk, k, blk.hfov_default) != 'ok':
            ok, why = False, 'reflection from %s: the mirror is not in its field' % k
    if ok and a == 'frame_in_frame' and not blk.marks and not (sc.setups.get(k) or {}).get('opening'):
        ok, why = False, 'frame_in_frame from %s: the set-up names no opening of its own' % k
    if ok and a == 'frame_in_frame' and blk.marks and not (sc.setups.get(k) or {}).get('opening'):
        # with a plan, an opening mark must stand between this set-up and the subject
        keep = b.setup
        b.setup = k
        try:
            op = geo_opening(sc, b)
        finally:
            b.setup = keep
        if not op:
            ok, why = False, 'frame_in_frame from %s: no opening of the plan between the set-up and the subject' % k
    sc._geo[key] = (ok, why)
    return ok, why


def mirror_mark(sc, k):
    """The plan's mark of the mirror a reflection from set-up k looks into (the set-up's own mirror, else the place's
    first), or None."""
    blk = sc.blk
    su_ = sc.setups.get(k) or {}
    mn = canon(su_.get('mirror') or (sc.place.get('mirrors') or [''])[0])
    if not mn or not blk:
        return None
    mk = blk._match_place_zh(mn) if RX['han'].search(mn) else blk._match_place(mn)
    return mk if mk in blk.marks else None


def geo_angle_any(sc, b, a):
    """Some set-up of the place (the forced one, when forced) can shoot angle a of beat b."""
    ks = [b.force['setup']] if b.force.get('setup') in sc.setups else \
        [k for k in sc.setup_keys if k not in (b.get('excl_setups') or ())]     # never a set-up the fix loop took off
    return any(geo_ok(sc, b, k, a)[0] for k in ks)


def pov_target(sc, b):
    """what a point of view looks at: the beat's thing (a reveal, a detail, a handover, or no partner),
    else the person or the thing the beat's own words look at, else the writer's own `with`/`to`; None: no POV."""
    near = b['with']
    if b.thing and (b.type in ('reveal', 'detail', 'handover') or not near):
        return ('thing', b.thing)
    present = [p for p in sc.people if not sc.blk or p in sc.blk.present(b.ts, max(b.te, b.ts + 0.01))]
    # the choice is read from the one language-neutral text (canon: the English when there is
    # one), so the EN and ZH builds of one spec choose the same POV; only the printed words of a thing come from the
    # build language when its own text names a look too
    do_c = canon(b.get('do')) or ''
    zh_c = bool(RX['han'].search(do_c))
    m = (LOOK_ZH if zh_c else LOOK_EN).search(do_c)
    if m:
        words = m.group(1).strip()
        ppl = named_people(sc, words, [p for p in present if p != b.who])
        if ppl:
            return ('person', ppl[0])
        if not RX['tag'].search(words) and not re.match(r'(?:him|her|them|you|me|us)\b', words, re.I):
            if (sc.lang == 'zh') != zh_c:
                mb = (LOOK_ZH if sc.lang == 'zh' else LOOK_EN).search(sc.T(b.get('do')) or '')
                if mb and mb.group(1).strip():
                    words = mb.group(1).strip()
                elif b.thing:
                    words = b.thing
            return ('thing', words)
    w = b.raw_with or (b.get('to') if isinstance(b.get('to'), str) else None)
    if w and w in present and w != b.who:
        return ('person', w)
    if b.thing:
        return ('thing', b.thing)
    return None


def shot_hfov(sc, b):
    return BK.hfov_for(b.view if b.view else BK.lib()['hfov']['default'], sc.aspect)


def geo_marks(sc, b):
    """(the mark behind the frame's subject, [(name, side, key)] the marks in view left to right), names in the build
    language; (None, []) without a plan or a set-up."""
    blk = sc.blk
    if not blk or not blk.marks or b.setup not in blk.setups:
        return None, []
    hf = shot_hfov(sc, b)
    fw = b.get('fwho') or b.who
    bh = None
    if fw in blk.tags:
        bh = blk.behind(b.setup, fw, blk_mid(sc, b, fw), hf)
    miv = [(blk._name(k), side, k) for k, side in blk.marks_in_view(b.setup, hf)]
    return (blk._name(bh) if bh else None), miv


def geo_opening(sc, b):
    """The opening mark a frame_in_frame looks through (its name), by the plan."""
    blk = sc.blk
    if not blk or not blk.marks or b.setup not in blk.setups:
        return ''
    su = blk.setups[b.setup]
    fw = b.get('fwho') or b.who
    st = blk.at(fw, blk_mid(sc, b, fw)) if fw in blk.tags else None
    if not st or not st['present']:
        return ''
    O, P = su['at'], st['xy']
    D = BK.dist(O, P)
    d = BK.nrm(BK.sub(P, O))
    for k, m in blk.marks.items():
        if not m['opening']:
            continue
        if blk._mark_dist(m, O) < blk.cam_spot:
            continue    # an opening at the camera's own spot is where the camera stands (B-VIEW), not a frame
        s = blk._ray_hit(dict(m, r=max(m['r'], 0.6)), O, d, 0.5)
        if (s is not None and s < D - 0.3) or (blk._mark_dist(m, P) <= 1.2):
            return blk._name(k)
    return ''


def frame_people(sc, b, A):
    """Everyone the frame of shot b holds: the people appears_in finds and the animals
    the frame shows, only those present in the shot's window; at medium size or wider also everyone present inside the
    set-up's field."""
    out = [p for p in appears_in(sc, b, A)]
    for x in (b.who, b['with']):
        if x and sc.is_animal(x) and animal_shows(sc, b, A, x) and x not in out:
            out.append(x)
    blk = sc.blk
    modes = shot_modes(sc, b, A) if blk else None
    if modes is not None:
        # with a plan and a set-up the frame holds exactly the people WHERE puts in it (the subject,
        # sharp, or soft at an edge); people the plan does not place keep the 3.5.4 rule
        seen = [p for p, m in modes.items() if m in ('subject', 'sharp', 'soft') and p in sc.people]
        out = [p for p in out if p not in blk.tags or p in seen] + [p for p in seen if p not in out]
    elif blk:
        pres = blk.present(b.ts, max(b.te, b.ts + 0.01))
        out = [p for p in out if p in pres or p not in blk.tags]
    elif A.get('class') in SEEN_TWO and b.size in ('medium', 'full', 'wide'):
        cands = [p for p in dict.fromkeys(sc.cast + sc.extras) if p in sc.people]
        for p in named_people(sc, (b.do_c or '') + ' ' + (b.do_z or ''), cands):
            if p not in out:
                out.append(p)
    return out


# ---------------------------------------------------------------- the solver

def is_action(sc, b):
    return b.type in ('hit', 'chase') or (sc.register == 'action' and b.type in ('confront', 'crowd'))


def scene_register(sc, beats):
    r = sc.spec.get('register')
    if r in lib()['registers']:
        return r
    types = [b.type for b in beats]
    if any(t in ('hit', 'chase') for t in types):
        return 'action'
    if 'confront' in types:
        return 'conflict'
    if 'intimate' in types:
        return 'intimate'
    if types.count('comic') * 2 >= len(types):
        return 'comedy'
    return 'drama'


def angle_ok_40(sc, b, a):
    """The 4.0 angle rules alone, for a choice kept from the last build."""
    if a == 'along_arm' and not (b['with'] and b.get('arm_owner') in (b.who, b['with'])):
        return False
    if a == 'pov' and not pov_target(sc, b):
        return False
    if a in ('pov', 'along_arm') and sc.is_animal(b.who):
        return False
    return a not in (b.get('excl_angles') or ())


def angle_ok(sc, b, a, A, used, spk_ok=False):
    if A.get('max') and used.get(a, 0) >= A['max']:
        return False
    if sc.vertical and A['class'] == 'two':
        return False  # a tall frame holds two faces in depth, one near and soft, one far and sharp
    if a == 'along_arm' and sc.is_animal(b['with']):
        return False  # an animal has no arm to look along
    if a in ('pov', 'along_arm') and sc.is_animal(b.who):
        return False  # no POV from an animal's eyes (it drew a hand), no arm of an animal to look along
    if a == 'along_arm' and not (b['with'] and b.get('arm_owner') in (b.who, b['with'])):
        return False  # only when the beat's own words stretch out the arm of one of the two
    if a == 'pov' and not pov_target(sc, b):
        return False  # a POV looks at the beat's thing, or at what the beat's own words look at
    if a in (b.get('excl_angles') or ()):
        return False  # the lint's fix loop took this angle off the shot
    if sc.blk and A.get('class') == 'shoulder':
        fn_ = frame_pair(sc, b, a)[1]
        if fn_ and any(e[0] == fn_ and e[2] != 'bturn' for e in face_events(sc, b)):
            return False  # never over the shoulder of someone whose face event falls in this shot
    for need in A.get('needs', []):
        if need == 'near' and not b['with']:
            return False
        if need == 'walk' and 'walk' not in b.needs:
            return False
        if need == 'thing' and not b.thing:
            return False
        if need == 'fg' and not any(sc.setup_near.values()):
            return False
        if need == 'opening' and not (sc.place.get('openings') or any(s.get('opening') for s in sc.setups.values())):
            return False
        if need == 'glass' and not (sc.place.get('glass') or any(s.get('glass') for s in sc.setups.values())):
            return False
        if need == 'mirror' and not (sc.place.get('mirrors') or any(s.get('mirror') for s in sc.setups.values())):
            return False
        if need == 'target' and not (b['with'] or b.thing):
            return False
        if need == 'silent' and 'silent' not in b.needs:
            return False
    speakers = set(onscreen_speakers(b))     # a voice-over opens no mouth
    mouths = A.get('mouths', 'who')
    if speakers:
        if len(speakers) > 1 and mouths != 'both' and not spk_ok:
            return False    # unless the plan shows every speaker in this frame (speaker_angle_ok)
        if mouths == 'none':
            return False
        if mouths == 'target' and b.who in speakers:
            return False
    # F-SEEN no longer steers the solver (the speaker's face, the hands, the looked-at thing and the last image are
    # CHECKs only, seen_check;: the reframes made the dialogue frontal and centred, composition 1.25)
    if b.who is None and a not in lib()['v353']['nobody']['angles']:
        return False
    if b.auto and a in ('top_down', 'pov'):
        return False    # 3.5.3
    return True


SEEN_TWO = ('two', 'depth', 'side', 'high')


def move_ok(sc, b, m, M, used, a):
    if M.get('regime') and M['regime'] != sc.regime:
        return False
    if sc.regime != 'handheld' and not M.get('regime'):
        return False
    if M.get('max') and used.get(m, 0) >= M['max'] and m != 'back_off':
        return False
    for need in M.get('needs', []):
        if need in ('walk', 'run', 'hit', 'approach', 'turn', 'event', 'thing', 'prop', 'near', 'near_active', 'pair', 'crowd'):
            if need not in b.needs:
                return False
        if need == 'fg' and not any(sc.setup_near.values()):
            return False
    if a == 'pov' and not M.get('pov_ok'):
        return False
    if M.get('pov_only') and a != 'pov':
        return False
    if b.get('still') and M.get('kind') == 'participant':
        return False    # a seated or still beat: the camera is not knocked or pushed by a body that does not move
    if m in (b.get('excl_moves') or ()):
        return False    # the lint's fix loop took this move off the shot
    # an insert or a scene with no people never
    # takes a move that comes back to a face
    ac = lib()['angles'].get(a, lib()['angles_forced'].get(a, {})).get('class')
    if (ac == 'insert' or b.who is None) and move_face_ref(m) and m not in lib()['v353']['insert_moves']:
        return False
    cls = M.get('classes')
    if cls and lib()['angles'].get(a, lib()['angles_forced'].get(a, {})).get('class') not in cls:
        return False
    return True


_FACE_REF = {}


def move_face_ref(m):
    """Does a move's wording come back to a face or the eyes (in either of its templates)?"""
    if m not in _FACE_REF:
        M = lib()['moves'].get(m, {})
        txt = ' '.join(T(M, 'en') + ' ' + T(M.get('free') or {}, 'en') for _ in (0,))
        _FACE_REF[m] = bool(re.search(r'\b(?:face|eyes)\b', txt))
    return _FACE_REF[m]


def module_hash(sc, b):
    """4.0 B43 (u2: a shot kept low_under from a set-up whose description had changed): the sticky signature carries a
    hash of the place module (its set-ups, their text, facing and sees included) and of the beat's people modules, so an
    edit of any of them re-solves the shots that read it."""
    if getattr(sc, '_place_hash', None) is None:
        sc._place_hash = h8(json.dumps(sc.place, sort_keys=True, ensure_ascii=False, default=str))
    ppl = [sc.P(x) for x in (b.who, b['with']) if x]
    return sc._place_hash + h8(json.dumps(ppl, sort_keys=True, ensure_ascii=False, default=str))


def reroll_avoid(b):
    """the (set-up, angle, move) choices a reroll took off this beat."""
    return [x for x in (b.get('reroll_avoid') or []) if isinstance(x, (list, tuple)) and len(x) >= 3]


def req_speakers(sc, b):
    """the people this shot must see speaking: every on-screen line's speaker present in the shot,
    except a line the spec plays over its listener (`over` on the say item or the beat)."""
    over = b.get('line_over') or []
    out = []
    for k, (l, vo) in enumerate(zip(b.lines or [], (b.get('line_vo') or []) + [False] * len(b.lines or []))):
        if vo or not l[0] or (k < len(over) and over[k]):
            continue
        if sc.blk and l[0] in sc.blk.tags and not sc.blk.present(b.ts, max(b.te, b.ts + 0.01)).__contains__(l[0]):
            continue
        if l[0] not in out:
            out.append(l[0])
    return out


def busy_lines(sc, b, A, frame, cued, vb):
    """every background person the frame holds (an extra, a stranger, a group) who
    has no part in this shot (not its actor or partner, no line, no listener cue) stays busy with their own task: the
    bible's `task`, else their own work in the place."""
    if sc.mode != 'scene' or A.get('class') in ('insert', 'pov') or b.angle == 'opener':
        return []
    P4 = lib()['p402']
    lang = sc.lang
    speak = set(onscreen_speakers(b))
    cue_who = set(cued) | ({vb.get('actor', vb.get('who')), vb.get('target')} if vb else set())
    out = []
    for p in frame:
        P = sc.P(p)
        bg = p in sc.extras or P.get('kind') in ('group', 'stranger') or not p.startswith('@')
        if not bg or p in (b.who, b['with']) or p in speak or p in cue_who or p in sc.inert or sc.is_animal(p):
            continue
        task = sc.T(P.get('task')).strip().rstrip('.。') if P.get('task') else ''
        if not task:
            # the activity the bible's own tag names ("the neighbour hanging washing on the balcony" | 在阳台上晾衣服的邻居)
            m_ = re.search(r'\b((?!wearing\b)[a-z]+ing\b.*)$', canon(P.get('tag')) or '')
            if m_:
                task = m_.group(1).strip() if lang == 'en' else T(P.get('tag'), 'zh').rsplit('的', 1)[0].strip() if '的' in T(P.get('tag'), 'zh') else ''
        if not task:
            task = fill(T(P4['busy_default'], lang), place=sc.T(sc.place.get('name')) or sc.T(sc.place.get('card')) or '')
        out.append(fill(T(P4['busy'], lang), who=sc.label(p), task=task))
    return out


def leak_owners(sc, b):
    """the people whose one timed leak falls inside shot b (WHO PLAYS WHAT promises it at that
    second), present in the shot's window."""
    av = getattr(sc, 'av', None)
    if not av or b.ts is None:
        return []
    out = []
    for d in av['beats']:
        w, lk = AC._leak_of(d)
        if not w or not lk or w not in sc.people:
            continue
        t = AC.act_time(canon(lk) if isinstance(lk, dict) else lk)
        if t is None and isinstance(lk, dict):
            t = AC.act_time(T(lk, 'zh'))
        if t is None or not (float(b.ts) <= t < float(b.te) or (t == float(b.te) == float(sc.dur))):
            continue
        if sc.blk and w in sc.blk.tags and w not in sc.blk.present(b.ts, max(b.te, b.ts + 0.01)):
            continue
        if w not in out:
            out.append(w)
    return out


def seen_need(sc, b):
    """the people shot b must show face on: every on-screen speaker of its lines and the
    owner of a leak that falls inside it."""
    out = list(req_speakers(sc, b))
    for w in leak_owners(sc, b):
        if w not in out:
            out.append(w)
    return out


def window_gaze(sc, b, who):
    """(mark key, the point the gaze meets) when who speaks in shot b toward a window or the world
    outside it: the beat's own words name a window, the glass or the outside (do, by, the line's how), and the facing
    at the line meets a window mark of the plan within 3 m; else None."""
    blk = sc.blk
    if not blk or who not in blk.tags or not blk.marks:
        return None
    W = lib()['v401']['window']
    words = ' '.join([b.do_c or '', b.do_z or ''] + [canon(b.get(k)) + ' ' + T(b.get(k), 'zh') for k in ('by',) if b.get(k)] +
                     [canon(how) + ' ' + T(how, 'zh') for sp, line, how in (b.lines or []) if sp == who and how])
    if not (re.search(W['rx_en'], words, re.I) or re.search(W['rx_zh'], words)):
        return None
    t = speaker_t(sc, b, who)
    st = blk.at(who, t)
    if not st['present'] or not st['xy']:
        return None
    d = BK.unit(st['faces'] or 0.0)
    best = None
    for k, m in blk.marks.items():
        nm = m['en'] + ' ' + (m['zh'] or '')
        if not (re.search(W['mark_en'], m['en'], re.I) or re.search(W['mark_zh'], m['zh'] or '')):
            continue
        s_ = blk._ray_hit(dict(m, r=max(m['r'], 0.6)), st['xy'], d, 0.05)
        if s_ is not None and s_ <= 3.0 and (best is None or s_ < best[0]):
            best = (s_, k)
    if not best:
        return None
    return best[1], BK.add(st['xy'], BK.mul(d, best[0]))


def window_ahead(sc, b, k, who, wg):
    """The set-up stands ahead of the face that looks out of the window: the face seen within 60 degrees of the gaze
    line, the camera no more than a metre beyond the glass (between the face and the window, or just outside it)."""
    blk = sc.blk
    t = speaker_t(sc, b, who)
    st = blk.at(who, t)
    su = blk.setups.get(k)
    if not su or not st['present']:
        return False
    ang = abs(BK.wrap180(BK.bearing(BK.sub(su['at'], st['xy'])) - (st['faces'] or 0.0)))
    return ang <= 60 and BK.dist(su['at'], st['xy']) <= BK.dist(wg[1], st['xy']) + 1.0


def speaker_t(sc, b, who):
    """The middle of who's first line window in shot b (the shot's middle when it has none)."""
    for (sp, line, how), (a, e) in zip(b.lines or [], b.windows or []):
        if sp == who:
            return (float(a) + float(e)) / 2.0
    return (float(b.ts) + float(b.te)) / 2.0


SPEAK_TWO = ('two', 'depth', 'side', 'wide')


def speaker_angle_ok(sc, b, a, req):
    """angle a can hold the speakers' faces: never a back view of a speaker, never a POV or an insert
    over a line, and a speaker who is not the frame's own subject only in a frame that holds two people face on (a two
    shot, two in depth, a side shot, a wide); over the shoulder shows its near person's back. With the plan, some set-up
    must also see every speaker's face or profile for this angle's frame pair."""
    ANG = dict(lib()['angles'], **lib()['angles_forced'])
    A = ANG.get(a) or {}
    cls = A.get('class')
    fw, fn = frame_pair(sc, b, a)
    if cls in ('pov', 'insert', 'back'):
        return False
    others = [x for x in req if x != fw]
    if others and cls not in SPEAK_TWO + ('face', 'profile', 'high', 'low', 'through'):
        return False
    if cls == 'depth' and fn in others:
        return False    # the near person of a two in depth is soft; a speaker is sharp
    if sc.blk:
        ks = [b.force['setup']] if b.force.get('setup') in sc.setups else sc.setup_keys
        if not any(speakers_seen(sc, b, k, req) and geo_ok(sc, b, k, a)[0] for k in ks):
            return False
    return True


def speakers_seen(sc, b, k, req=None):
    """set-up k sees every required speaker of shot b front, three-quarter or in profile, inside its
    field, at the second of their line."""
    blk = sc.blk
    req = req_speakers(sc, b) if req is None else req
    if not blk or k not in blk.setups or not req:
        return True
    su = blk.setups[k]
    hf = BK.hfov_for(lib()['sizes'].get(b.size or 'medium', {}).get('views', ['63'])[0], sc.aspect) if b.get('size') else blk.hfov_default
    for x in req:
        if x not in blk.tags:
            continue
        t = speaker_t(sc, b, x)
        st = blk.at(x, t)
        if not st['present']:
            continue
        if blk.sees(k, x, t) not in ('front', 'three_quarter', 'profile'):
            return False
        if BK.dist(st['xy'], su['at']) < 0.4 or abs(blk._rel(su, st['xy'])) > hf / 2.0 + blk.G['bearing_slack']:
            return False
    return True


def subject_side(sc, b):
    who, w = b.who, b['with']
    if w and who in sc.pos and w in sc.pos:
        return 'left' if sc.pos[who] < sc.pos[w] else 'right'
    if who in sc.pos and len(sc.order) > 1:
        return 'left' if sc.pos[who] < len(sc.order) / 2.0 else 'right'
    return None


def solve(sc, beats):
    L = lib()
    ANG = dict(L['angles'])
    ANG.update(L['angles_forced'])
    MOV = L['moves']
    reg = L['registers'][sc.register]
    n = len(beats)
    used_a, used_m = {}, {}
    sticky = {}
    if sc.prev_res and not sc.fresh:
        occ = {}
        for s in sc.prev_res.get('shots', []):
            sticky.setdefault(s.get('sig'), []).append(s)
    sig_occ = {}
    # the turn: 4.0 (DECISIONS #2) the first beat with a `turn` (acting.first_turn); else 3.5.6's rule, the first hit,
    # confront or reveal after shot 2
    sc.turn = getattr(sc, 'turn_preset', None)
    op0 = 1 if (beats and beats[0].get('opener_shot')) else 0     # shot counts start after the 0.5 s opener
    if sc.turn is None:
        for b in beats:
            if b.i - op0 >= 2 and b.type in ('hit', 'confront', 'reveal'):
                sc.turn = b.i
                break
    bold_used = False
    low_used = False
    hit_on_plan(sc, beats)      # 2.4.2: which fight blows at chest frame their target
    for b in beats:
        st = b.get('status')
        if st not in ('power', 'humbled'):
            st = None
            feel = T(b.get('feel'), 'en').lower()
            if re.search(r'humiliat|ashamed|shame|crushed|small|beaten|begs?|pleading', feel):
                st = 'humbled'
            elif sc.register in ('conflict', 'action') and b.type in ('confront',) and b.lines:
                st = 'power'
        b.status = st
        nxt = beats[b.i + 1] if b.i + 1 < len(beats) else None
        b.reaction_in_frame = bool(onscreen_speakers(b) and b['with'] and not (nxt and nxt.who == b['with']))
        b.arm_owner = arm_owner(sc, b)      # whose arm along_arm looks along
    for b in beats:
        i = b.i
        prev = beats[i - 1] if i else None
        prev2 = beats[i - 2] if i > 1 else None
        last = i == n - 1
        bt = L['beats'][b.type]
        b.last = last
        sig = h8(json.dumps([b.type, b.who, b['with'], b.thing_c, sorted(b.needs), [l[0] for l in b.lines], b.force,
                             b.roll, last, sc.place_key or sc.place.get('name'), sc.regime, sc.register, sc.aspect,
                             sc.glass, sc.seed, sc.genre, module_hash(sc, b)], sort_keys=True, ensure_ascii=False))
        b.sig = sig
        chosen = None
        olds = [o for o in (sticky.get(sig) or []) if id(o) not in sig_occ]
        if olds:
            o = min(olds, key=lambda x: (abs(int(x.get('n', 0)) - (i + 1)), int(x.get('n', 0))))
            sig_occ[id(o)] = True
            ok = o.get('angle') in ANG and o.get('move') in MOV
            if ok and prev and prev.angle == o['angle'] and prev.who == b.who and b.cut != 'jump':
                ok = False
            if ok and prev and (prev.setup, prev.angle, prev.height) == (o.get('setup'), o.get('angle'), o.get('height')):
                ok = False
            if ok and ANG[o['angle']].get('max') and used_a.get(o['angle'], 0) >= ANG[o['angle']]['max']:
                ok = False
            # a kept choice must still fit the plan, the 4.0 angle rules and the fix loop's exclusions
            if ok and not b.force.get('angle') and (not angle_ok_40(sc, b, o['angle'])
                                                     or (sc.blk and o.get('setup') in sc.setups and not geo_ok(sc, b, o['setup'], o['angle'])[0])):
                ok = False
            if ok and (o.get('move') in (b.get('excl_moves') or ()) or o.get('setup') in (b.get('excl_setups') or ())):
                ok = False
            if ok and bool(b.get('opener')) != (o.get('angle') == 'opener'):
                ok = False      # the opener is kept only as the opener
            if ok and not b.force.get('angle') and centre_asked(sc, b) and ANG[o['angle']].get('class') in CENTRE_SKIP:
                ok = False      # a shot centred on request keeps no one-sided angle
            if ok:
                chosen = o
        fa = b.force.get('angle')
        fm = b.force.get('move')
        if fa is not None and not (isinstance(fa, str) and fa in ANG):
            fa = None
        if fa in ('pov', 'along_arm') and sc.is_animal(b.who) and 'F-ANIMAL' not in sc.keep:
            sc.fixes.append(('shot %d' % (i + 1), 'F-ANIMAL', 'force.angle %s on %s' % (fa, b.who), lib()['v40_auto']['animal']['pov_note']))
            fa = None
        fa = forced_angle_fix(sc, b, fa)
        if fm == 'pushed_back' and not b.get('approacher') and 'F-MOVE' not in sc.keep:
            # "pushed back one step as X steps in" needs someone who steps in, in the beat's own words
            sc.fixes.append(('shot %d' % (i + 1), 'F-MOVE', 'force.move pushed_back',
                             'sidestep: nobody steps in in the beat\'s own words (steps in, closes in, advances, 逼近, 上前)'))
            fm = 'sidestep'
        if b.get('opener'):
            # a cut-in clip opens on a full shot from a non-card set-up on the camera
            # side that sees every present face, the camera breathing; 3.5.6's E06 (no wide in shots 1-2) is off here
            fa = 'opener'
            fm = fm if (isinstance(fm, str) and fm in MOV and MOV[fm].get('kind') in ('quiet', 'still', 'glide')) else \
                ('locked' if sc.regime == 'static' else ('glide_along' if sc.regime == 'smooth' else 'sidestep'))
        if isinstance(fm, dict):
            fm = canon(fm) and fm   # a hand-written move in two languages stays text
        if chosen:
            a, m = chosen['angle'], chosen['move']
            b.sticky = True
        else:
            angles = dict(bt['angles'])
            moves = dict(bt['moves'])
            if b.who is None:
                angles = dict(lib()['v353']['nobody']['angles'])
            else:
                angles.setdefault('three_quarter', 0)
            for q in ('sidestep', 'tilt_up'):
                moves.setdefault(q, 0)
            if sc.regime == 'static':
                moves = {'locked': 2}
            elif sc.regime == 'smooth':
                moves = {'glide_side': 3, 'glide_along': 1}
            for k2, v in (reg.get('plus') or {}).items():
                if k2 in angles:
                    angles[k2] += v
                if k2 in moves:
                    moves[k2] += v
            if b.force.get('still'):
                moves = {'locked': 3}
            best = None
            # a shot that holds a line sees its speaker (front, three-quarter or profile): first only the
            # angles that can, then (nothing can) every angle, with a CHECK
            req = seen_need(sc, b)      # + the owner of a leak in this shot
            # a shot that holds an emergence shows the person coming, never only an insert or a POV
            ems_here = [e for e in (sc.blk.emergences(b.ts, b.te) if sc.blk else []) if e[1]['t'] < float(b.te) - 0.5]
            need1 = bool(req) or bool(ems_here)
            seq = [(True, a) for a in angles] + ([(False, a) for a in angles] if need1 else [])
            for spk_pass, a in seq:
                if not spk_pass and need1 and best is not None:
                    break
                if spk_pass and req and not fa and not speaker_angle_ok(sc, b, a, req):
                    continue
                if spk_pass and ems_here and not fa and ANG[a].get('class') in ('insert', 'pov'):
                    continue
                A = ANG[a]
                if not fa and A.get('class') in CENTRE_SKIP and centre_asked(sc, b):
                    continue    # a shot centred on request: no angle with a soft mass on one side
                if not fa and not angle_ok(sc, b, a, A, {} if (spk_pass and req) else used_a, spk_ok=bool(spk_pass and req)):
                    continue    # seeing the speaker comes before the variety cap of an angle
                if A.get('max') and reroll_avoid(b) and sc.prev_res and \
                        used_a.get(a, 0) + sum(1 for s_ in sc.prev_res.get('shots', []) if int(s_.get('n', 0) or 0) > i + 1
                                               and s_.get('angle') == a) >= A['max']:
                    continue    # a reroll never takes a capped angle a later kept shot holds (it would re-solve it)
                if fa and a != fa:
                    continue
                if not fa and sc.blk and not geo_angle_any(sc, b, a):
                    continue    # no set-up of the plan can shoot this angle for these positions
                rep_risk = not fa and same_face_risk(sc, b, a, prev)
                for m in moves:
                    M = MOV.get(m)
                    if not M:
                        continue
                    if not (fm or b.force.get('still')) and not move_ok(sc, b, m, M, used_m, a):
                        continue
                    s = angles[a] + moves[m]
                    if A.get('fav'):
                        s += 1
                    if prev and prev.angle == a and prev.who == b.who and b.cut != 'jump':
                        s -= 5
                    if prev and ANG[prev.angle]['class'] == A['class']:
                        s -= 1 if prev.who != b.who else 3
                    if rep_risk:
                        s -= 6      # only the last shot's set-up can shoot this angle on the same face (B-REPEAT)
                    kinds = [MOV[x.move]['kind'] for x in (prev, prev2) if x and x.move in MOV]
                    if len(kinds) == 2 and kinds[0] == kinds[1] == M['kind']:
                        s -= 3
                    if prev and prev.move == m:
                        s -= 2
                    # every frame different: an angle already used in the scene costs a little more each time
                    s -= 1.5 * used_a.get(a, 0)
                    if any(x.angle == a and x.who == b.who and x.move == m for x in beats[:i]):
                        s -= 3
                    if i - op0 >= 2 and A.get('near_layer') and not any(ANG[x.angle].get('near_layer') for x in (prev, prev2) if x):
                        s += 2
                    if i - op0 <= 2 and (A.get('bold') or M.get('bold')) and not bold_used:
                        s += 2
                    if a == 'low_under' and (sc.place.get('ceiling') or sc.place.get('overhead')) and not low_used:
                        s += 1
                    if last:
                        s += 3 if M.get('last') else -9
                        if A['class'] == 'wide':
                            s -= 9
                    if m == 'back_off' and used_m.get('back_off'):
                        s -= 9
                    if M.get('hard'):
                        s += reg.get('hard', 0)
                    if reg.get('participant_every') and M['kind'] == 'participant':
                        if not any(x and MOV[x.move]['kind'] == 'participant' for x in (prev, prev2)):
                            s += 2
                    if sc.turn is not None and i == sc.turn and M['kind'] in ('participant', 'reveal'):
                        s += 3
                    if sc.turn is not None and i == sc.turn + 1 and M['kind'] == 'quiet':
                        s += 3
                    if (b.type in ('talk', 'listen') and prev and prev.type in ('talk', 'listen', 'confront')
                            and prev.who == b['with'] and prev.angle == 'ots' and a == 'ots'):
                        s += 4
                    if reg.get('no_push_punchline') and b.type == 'comic' and b.lines and m == 'step_in':
                        s -= 9
                    if a == 'pov' and any(x and x.angle == 'pov' for x in (prev, prev2)):
                        s -= 3
                    # status by angle (VIRAL): low for power, high for the humbled
                    if b.status == 'power':
                        s += 4 if a == 'low_under' else (-3 if a in ('high_down', 'top_down') else 0)
                    elif b.status == 'humbled':
                        s += 4 if a == 'high_down' else (-3 if a == 'low_under' else 0)
                    # a line with no reaction shot after it keeps the listener's face in the frame
                    if b.lines and b['with'] and b.reaction_in_frame and A.get('mouths') == 'both':
                        s += 5 if sc.vertical else 3
                    # E06: the first shots stand close, the establishing wide comes at shot 3 or later
                    if i - op0 < 2 and A['class'] == 'wide':
                        s -= 6
                    if i == op0 and sc.carry and sc.carry.get('last', {}).get('angle') == a:
                        s -= 3
                    if is_action(sc, b) and A['class'] in ('side', 'profile', 'two') and 'full' in A['sizes'] and A['sizes'][0] == 'full':
                        s -= 2
                    s += tiny(sc.id, sc.seed, i, a, m, b.roll)
                    if any(x[1] == a and x[2] == m for x in reroll_avoid(b)):
                        s -= 100    # a rerolled shot never takes its old angle and move again
                    if best is None or s > best[0]:
                        best = (s, a, m)
            if best is None and not fa and sc.blk and b.who is not None:
                # nothing of the beat's own list fits the plan (the partner of every two-person angle stands
                # out of the frame, or the fix loop took the set-ups that could): the first single view some set-up
                # can shoot, one that sees the speakers first
                resc = [x for x in lib()['p402']['rescue_angles'] if x in ANG and x not in (b.get('excl_angles') or ())]
                ok_ = [x for x in resc if geo_angle_any(sc, b, x) and angle_ok(sc, b, x, ANG[x], {}, spk_ok=True)]
                spk = [x for x in ok_ if not req or speaker_angle_ok(sc, b, x, req)]
                if spk or ok_:
                    best = (0, (spk or ok_)[0], 'locked' if sc.regime == 'static' else ('glide_along' if sc.regime == 'smooth' else 'sidestep'))
            if best is None:
                a = fa or ('wide_small' if b.who is None else 'three_quarter')
                m = 'locked' if sc.regime == 'static' else ('glide_along' if sc.regime == 'smooth' else 'sidestep')
                if isinstance(fm, str) and fm in MOV:
                    m = fm
            else:
                a, m = best[1], best[2]
            if isinstance(fm, str) and fm in MOV:
                m = fm
            b.sticky = False
        if fa and fa in ANG:
            a = fa
        if fa == 'opener' and fm:
            m = fm
        b.angle, b.move = a, m
        b.fwho, b.fnear = frame_pair(sc, b, a)
        if fm and not (isinstance(fm, str) and fm in MOV):
            b.move_text = fix_move_text(sc, retime_text(sc, sc.T(fm, 'shot %d force.move' % (i + 1)), b.i, 'shot %d force.move' % (i + 1)),
                                        'shot %d force.move' % (i + 1), b.event_t or b.ts)
        used_a[a] = used_a.get(a, 0) + 1
        used_m[m] = used_m.get(m, 0) + 1
        if ANG[a].get('bold') or MOV.get(m, {}).get('bold'):
            bold_used = True
        if a == 'low_under':
            low_used = True
        if chosen:
            for f in ('size', 'view', 'height', 'setup'):
                b[f] = chosen.get(f)
            if b.size not in L['sizes'] or b.view not in L['views'] or b.setup not in sc.setups or not sees_ok(sc, b, b.setup) \
                    or (sc.blk and not geo_ok(sc, b, b.setup)[0]) or (sc.blk and not wide_fit(sc, b, b.setup)[0]) \
                    or (b.get('opener') and sc.opener and b.setup != sc.opener.get('setup')):
                b.sticky = False
                pick_rest(sc, b, prev, prev2)
            else:
                b['_wide'] = wide_class(sc, b)      # a kept wide counts as the generation's first wide
        else:
            pick_rest(sc, b, prev, prev2)
        place(sc, b)
        # reported fixes on forced choices
        if fm == 'back_off' and used_m.get('back_off', 0) > 1 and 'F-WALK' not in sc.keep:
            b.move = 'walk_alongside' if 'walk' in b.needs else 'sidestep'
            sc.fixes.append(('shot %d' % (i + 1), 'F-WALK', 'back_off (a second one)', b.move))
    sees_notes(sc, beats)
    setup_use_check(sc, beats)
    axis_check(sc, beats)
    return beats


def axis_side(blk, k, a, c, t):
    """+1 / -1: the side of the line from a to c (at second t) set-up k stands on; 0 on the line or unknown."""
    su = blk.setups.get(k)
    sa, sb = blk.at(a, t), blk.at(c, t)
    if not su or not sa['present'] or not sb['present'] or not sa['xy'] or not sb['xy']:
        return 0
    ax, ay = sa['xy']
    bx, by = sb['xy']
    cx, cy = su['at']
    cr = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    L = math.hypot(bx - ax, by - ay)
    if L < 0.3 or abs(cr) / L < 0.3:
        return 0
    return 1 if cr > 0 else -1


def axis_check(sc, beats):
    """2.3.0 CHECK B-AXIS: two consecutive shots whose set-ups stand on opposite sides of the line between the two main
    people at the cut swap them on screen; named unless the spec asks for it (`cross`)."""
    blk = sc.blk
    if not blk or not blk.main or not geometry_on(sc):
        return
    a, c = blk.main[0], blk.main[1]
    shown = lambda b: any(geo_in(sc, b, x) or (geo_in(sc, b, x) is None and x in (b.get('fwho') or b.who, b['with']))
                          for x in (a, c))
    for p, b in zip(beats, beats[1:]):
        if p.setup not in blk.setups or b.setup not in blk.setups or 'pov' in (p.angle, b.angle) or p.setup == b.setup:
            continue
        if p.get('cross_shot') or b.get('cross_shot') or 'B-AXIS' in sc.keep:
            continue
        t = float(b.ts)
        s1, s2 = axis_side(blk, p.setup, a, c, t), axis_side(blk, b.setup, a, c, t)
        if not s1 or not s2 or s1 == s2 or not shown(p) or not shown(b):
            continue
        same = [k for k in plan_setups(sc) if k in blk.setups and axis_side(blk, k, a, c, t) == s1]
        sc.checks.append(('shot %d' % (b.i + 1), 'B-AXIS', 'shots %d and %d stand on opposite sides of the line between %s and '
                          '%s at %s s (set-ups %s and %s), so the two swap sides of the screen at the cut and nothing in the '
                          'spec asks for it. Advice: force shot %d onto a set-up on the side of shot %d (%s), or name the '
                          'jump in blocking.cross when it is wanted' %
                          (p.i + 1, b.i + 1, a, c, fmt_t(t), p.setup, b.setup, b.i + 1, p.i + 1, ', '.join(same) or 'none in the plan')))


def setup_use_check(sc, beats):
    """2.3.0 CHECK B-SETUP3: a clip shoots at most two shots from one set-up when the plan has three or more (the
    set-up choice avoids a third use); one that is left names its shots and why no other set-up could take them."""
    own = plan_setups(sc)
    if len(own) < 3 or not geometry_on(sc):
        return
    use = {}
    for b in beats:
        if b.setup and b.angle != 'opener':
            use.setdefault(b.setup, []).append(b)
    for k, bs in use.items():
        if len(bs) < 3:
            continue
        why = []
        for b in bs:
            if b.force.get('setup') == k:
                why.append('shot %d forces it' % (b.i + 1))
                continue
            alt = [x for x in sc.setup_keys if x != k and x not in (b.get('excl_setups') or ()) and sees_ok(sc, b, x) and
                   (not sc.blk or (geo_ok(sc, b, x)[0] and (x not in sc.blk.setups or sc.blk.synth.get(x) != 'wide' or wide_class(sc, b, x))))]
            if not alt:
                why.append('shot %d: no other set-up sees %s\'s face on this side of the line' % (b.i + 1, b.get('fwho') or b.who))
        msg = ('shots %s all come from set-up %s (the plan has %d)%s. Advice: force another set-up or angle on one of '
               'them, or add a set-up to the place that sees the face from this side' %
               (', '.join(str(b.i + 1) for b in bs), k, len(own), (': ' + '; '.join(why)) if why else ''))
        if len(why) == len(bs):
            # every shot is forced there or has no other set-up that sees the face: the plan's limit, a tip
            sc.tips.append('B-SETUP3: ' + msg)
        else:
            sc.checks.append(('shots %s' % ', '.join(str(b.i + 1) for b in bs), 'B-SETUP3', msg))


def method_check(sc, text):
    """2.3.0 CHECK F-METHOD (acting_style "paragraph"): no acting-method word in the prompt outside the spoken lines (en:
    want, tactic, task, goal, objective, obstacle, beat, intention; zh: 想, 办法, 任务, 目标, 策略, the eyes' job, the thought behind
    the eyes). Each word is named with its sentence: they come from the spec's own words, so rewrite that field."""
    if not WR.paragraph_mode(sc) or 'F-METHOD' in sc.keep:
        return
    P = WR.lib()['para']
    rx = re.compile(P['method_zh'] if sc.lang == 'zh' else P['method_en'], 0 if sc.lang == 'zh' else re.I)
    body = re.sub(r'\{[^{}\n]*\}', '{}', text or '')
    hits = []
    for sent in re.split(r'(?<=[.。;；!?！？])\s*', body):
        for m in rx.finditer(sent):
            hits.append('"%s" in "%s"' % (m.group(0), _short(sent.strip(), 70).strip('"')))
    if hits:
        msg = ('acting_style "paragraph" keeps acting-method words out of the prompt; %d left, from the spec\'s own words: %s. '
               'Rewrite those fields as plain behaviour' % (len(hits), '; '.join(hits[:6]) + (' …' if len(hits) > 6 else '')))
        if (sc.spec or {}).get('acting_style') == 'paragraph':
            sc.checks.append(('prompt', 'F-METHOD', msg))      # asked for by name: a CHECK
        else:
            sc.tips.append('F-METHOD: ' + msg)                 # the default style: named in NOTES


# 2.3.2 CHECK F-PLACE-THING: a room or a shop named after a thing ("the boot room", 靴子间, "the flower shop") in the
# place's own words is drawn as that thing: the radio room's door "to the boot room" (通向靴子间的门) drew a row of
# boots (the RADIO A/B, 21.11). The words and the things they draw: lib_lint.json words.place_thing.
_PLACE_THING = None


def place_thing_rows():
    """[(pattern, the word as listed, the thing it draws)] of both languages. English: a space also matches a hyphen or
    no space ("boot-room", "bookshop"), with a plural; Chinese: as written."""
    global _PLACE_THING
    if _PLACE_THING is None:
        W = LN.lib()['words'].get('place_thing') or {}
        rows = []
        for w, thing in (W.get('en') or {}).items():
            parts = [re.escape(x).replace("'", "['’]") for x in w.split()]
            rx = r'(?<![A-Za-z0-9_-])' + r'[\s-]*'.join(parts) + ('s?' if w[-1:].isalpha() else '') + r'(?![A-Za-z0-9_-])'
            rows.append((re.compile(rx, re.I), w, thing))
        for w, thing in (W.get('zh') or {}).items():
            rows.append((re.compile(re.escape(w)), w, thing))
        _PLACE_THING = rows
    return _PLACE_THING


def _place_leaves(node, path, lang, out):
    """(path, text as the build prints it) of every free text of a place record: a {"en", "zh"} text in the build's
    language (else the other), a plain string as written; its sound, its card tag, its hour and its other cards left out."""
    if isinstance(node, str):
        if node.strip():
            out.append((path, node))
    elif isinstance(node, dict):
        txt = {k: node[k] for k in ('en', 'zh') if isinstance(node.get(k), str)}
        if txt and T(txt, lang).strip():
            out.append((path, T(txt, lang)))
        for k, v in node.items():
            if k not in ('en', 'zh', 'sound', 'cards', 'card', 'hour'):
                _place_leaves(v, '%s.%s' % (path, k), lang, out)
    elif isinstance(node, list):
        for n, v in enumerate(node):
            _place_leaves(v, '%s[%d]' % (path, n), lang, out)
    return out


def place_thing_check(sc, text):
    """2.3.2 CHECK F-PLACE-THING: a word of the list (a room or a shop named after a thing) in the place's own words (its
    name, map, marks, spots, set-ups, light; the spec's place or the bible's) that the written prompt prints too, outside
    the spoken lines and the user's own clauses that hold it (a `do`, an act, the treatment: the spec and the bible
    outside the places). One CHECK per word, naming the fields that hold it; `keep: ["F-PLACE-THING"]` silences it."""
    if 'F-PLACE-THING' in sc.keep or not isinstance(sc.place, dict) or not text:
        return
    root = ('bible.places.%s' % sc.place_key) if sc.place_key else 'place'
    leaves = _place_leaves(sc.place, '', sc.lang, [])
    body = re.sub(r'\{[^{}\n]*\}', ' ', text)        # the spoken lines are the user's words
    own = [x for k, v in (sc.spec or {}).items() if k not in ('place', 'bible') for x in _strs(v)] + \
        [x for k, v in (sc.bible or {}).items() if k != 'places' for x in _strs(v)]
    for rx, word, thing in place_thing_rows():
        where = list(dict.fromkeys(p.lstrip('.') or 'text' for p, t in leaves if rx.search(t)))
        if not where:
            continue
        # a clause of the user's own words (a `do`, an act, the treatment) prints as written: it is not the place's
        b2 = body
        for c in sorted({c.strip() for x in own if rx.search(x) for c in re.split(r'[;；,，.。:：!?！？\n]', x)
                         if rx.search(c) and len(c.strip()) >= 4}, key=len, reverse=True):
            b2 = b2.replace(c, ' ' * len(c))
        m = rx.search(b2)
        if not m:
            continue
        sc.checks.append(('place', 'F-PLACE-THING',
                          '"%s" names a place after a thing (%s); it stands in the place\'s words (%s: %s) and the prompt '
                          'prints it, so the model may draw %s in the frame. Name the place without the thing ("the '
                          'insulated outer door"), or, when the %s should be seen, add "F-PLACE-THING" to the spec\'s `keep`'
                          % (m.group(0), thing, root, ', '.join(where[:6]) + (', …' if len(where) > 6 else ''), thing, thing)))


# 2.3.2 CHECK C-WINDOW: a set-up whose camera position is a window ("at the frosted window", "by the window", 在小窗边,
# 窗前) is read by the model as outside, looking in through the glass (the RADIO A/B, round 2). Set-up words that
# already say the room side ("inside the room", 屋里) or mean outside ("outside the window", 窗外) pass.
WINDOW_SETUP = {
    'en': re.compile(r"^(?!.*\b(?:inside|indoors|within|outside)\b)(?:.*\b(?:at|by|from|beside|near|against)\s+(?:the|a|an|"
                     r"its|one)\s+(?:[\w-]+\s+){0,2}windows?\b|\s*(?:the|a|an)\s+(?:[\w-]+\s+){0,2}windows?\b)", re.I),
    'zh': re.compile(r"^(?!.*(?:屋里|房间里|室内|屋内|窗外))[^，,]*?(?:窗边|窗前|窗旁|窗口|窗台边)")}


def window_setup_check(sc):
    """2.3.2 CHECK C-WINDOW: a set-up a shot uses whose position words (before "toward", "looking", "across"…; in Chinese
    the first clause) put the camera at a window; one CHECK per set-up; `keep: ["C-WINDOW"]` silences it."""
    if 'C-WINDOW' in sc.keep:
        return
    used = list(dict.fromkeys(b.get('setup') for b in (getattr(sc, 'beats', None) or []) if b.get('setup')))
    root = ('bible.places.%s' % sc.place_key) if sc.place_key else 'place'
    for k in used:
        su = sc.setups.get(k)
        if not isinstance(su, dict):
            continue
        txt = T({x: su[x] for x in ('en', 'zh') if isinstance(su.get(x), str)} or su.get('text'), sc.lang)
        if not txt:
            continue
        lg = 'zh' if RX['han'].search(txt) else 'en'
        pos = position_part(txt) if lg == 'en' else re.split(r'[，,]|望向|朝向|看向', txt, 1)[0]
        if WINDOW_SETUP[lg].search(pos):
            sc.checks.append(('set-up %s' % k, 'C-WINDOW',
                              'the words of set-up %s ("%s", %s.setups.%s) put the camera at a window: the model reads it as '
                              'outside, looking in through the glass. Say the room side ("inside the room, by the window, '
                              'looking in"; 屋里，窗边，朝屋里看), or keep it when the view through the glass is wanted '
                              '(`keep: ["C-WINDOW"]`)' % (k, pos.strip(), root, k)))


PEAK_AT_EN = re.compile(r"\b(?:backs?\s+(?:to|against)|(?:leans?|leaning|pressed|presses)\s+(?:on|against)|against|"
                        r"(?:hands?|palms?)\s+(?:flat\s+)?(?:on|against))\s+(?:the\s+|his\s+|her\s+|their\s+|its\s+)?([^,.;@]+)", re.I)
PEAK_AT_ZH = re.compile(r"(?:背靠着|背靠在|背抵着|靠在|倚在|靠着|按在|平按在|贴在)([^，。；,;@]+)")


def peak_thing_check(sc):
    """2.3.2 CHECK B-PEAK-THING: the peak beat's `do` or `by` names a thing of the plan (a mark, by its name or its key:
    "his back against the boot-room door") that the peak shot's set-up does not see: the peak is framed by the face and
    the thing leaves the frame (the RADIO A/B, round 2). `keep: ["B-PEAK-THING"]` silences it."""
    if not sc.blk or 'B-PEAK-THING' in sc.keep:
        return
    for b in getattr(sc, 'beats', None) or []:
        if not b.get('peak') or b.get('setup') not in sc.blk.setups:
            continue
        # only a body set at the thing ("his back against the boot-room door", "leans on the rail", 背靠着门): a thing
        # the peak merely looks at or works on stays the face's business
        en = ' '.join(m.group(1) for m in PEAK_AT_EN.finditer(canon(b.get('do')) + '; ' + canon(b.get('by'))))
        zh = ' '.join(m.group(1) for m in PEAK_AT_ZH.finditer(T(b.get('do'), 'zh') + '；' + T(b.get('by'), 'zh')))
        txt = ' ' + re.sub(r'\s+', ' ', en.lower()) + ' '
        named = []
        for k, m in sc.blk.marks.items():
            for nm in (m.get('en'), k.replace('_', ' ')):
                core = sc.blk._core(nm)
                if len(core) >= 3 and re.search(r'(?<![a-z])' + re.escape(core) + r'(?![a-z])', txt):
                    named.append(k)
                    break
        for ph in re.split(r'\s+', zh.strip()) if zh.strip() else []:
            kz = sc.blk._match_place_zh(ph)
            if kz and kz in sc.blk.marks and kz not in named:
                named.append(kz)
        lost = [k for k in named if sc.blk._mark_visible(k, b.setup, None) != 'ok']
        if lost:
            seen = [x for x in sc.blk.setups if all(sc.blk._mark_visible(k, x, None) == 'ok' for k in lost)]
            sc.checks.append(('shot %d' % (b.i + 1), 'B-PEAK-THING',
                              'the peak (shot %d) names %s, which set-up %s does not see: the frame keeps the face and '
                              'loses the thing. Force a set-up that sees it (%s) with `force.setup`, or keep it when the '
                              'thing is not part of the peak (`keep: ["B-PEAK-THING"]`)'
                              % (b.i + 1, ', '.join(lost), b.setup, ', '.join(seen) or 'none: add one to the place')))


def plan_setups(sc):
    """the place's own set-ups (the plan's high wides and the card's synthesized viewpoint left out)."""
    return [k for k in sc.setup_keys if not (sc.blk and sc.blk.synth.get(k))]


def named_people(sc, text, cands):
    """The people a text names by tag or name (no pronouns)."""
    out = []
    for p in cands:
        names = {p}
        for k in ('name', 'tag'):
            for lg in ('en', 'zh'):
                nm = T(sc.P(p).get(k), lg)
                if nm and len(nm) >= 2:
                    names.add(nm)
        tags = [nm for nm in names if nm.startswith('@')]
        if any(re.search(re.escape(nm) + r'(?![A-Za-z0-9_])', text) for nm in tags) or names_in(text, [nm for nm in names if not nm.startswith('@')]):
            out.append(p)
    return out


def end_needs(sc):
    """F-SEEN: the people and the things the screenplay's final image (`end`) names."""
    e = sc.spec.get('end')
    sc.end_people, sc.end_things = [], []
    if not e or getattr(sc, 'mode', 'scene') != 'scene':
        return
    txt = canon(e) + ' ' + (T(e, 'zh') if isinstance(e, dict) else '')
    sc.end_people = named_people(sc, txt, [p for p in sc.cast + sc.extras if p in sc.people])
    sc.end_things = [k for k, names in thing_names(sc).items() if names_in(txt, names)]


def face_ok(sc, b, sp):
    """F-SEEN: does the shot show sp's face in frame, sharp, with the mouth readable?"""
    A = dict(lib()['angles'], **lib()['angles_forced']).get(b.angle, {})
    cls = A.get('class')
    if b.size in ('wide', 'full', 'insert'):
        return False
    if sp == b.who:
        return cls not in ('back', 'wide', 'insert', 'pov') and A.get('mouths') != 'none'
    if sp == b['with']:
        return cls in ('two', 'side') or (cls == 'pov' and A.get('mouths') == 'target')
    return False


def seen_name(sc, x):
    """A thing (a key or free text) for a CHECK line, in English."""
    if isinstance(x, str) and x in sc.things:
        return T(sc.things[x].get('name') or sc.things[x].get('tag'), 'en') or x
    return x if isinstance(x, str) else (canon(x) or '')


def seen_check(sc, beats):
    """the script never re-frames a shot for it. It reports, as advice
    for the writer: a line whose speaker the frame does not show sharp with the mouth readable, a hands action framed
    chest-up, a thing two people look at that the frame may not hold, and a screenplay's final image the last shot may
    not hold whole. keep ["F-SEEN"] silences it."""
    if 'F-SEEN' in sc.keep or getattr(sc, 'mode', 'scene') != 'scene':
        return
    L = lib()
    ANG = dict(L['angles'], **L['angles_forced'])
    S = L['v354']['seen_check']
    for b in beats:
        cls = ANG[b.angle]['class']
        frame = '%s %s' % (b.angle, b.size)
        where = 'shot %d' % (b.i + 1)
        for sp in onscreen_speakers(b):
            if not face_ok(sc, b, sp):
                sc.checks.append((where, 'F-SEEN', fill(S['speaker'], who=sp, frame=frame)))
        if b.hands and cls != 'insert' and b.size in ('chest', 'close', 'tight'):
            sc.checks.append((where, 'F-SEEN', fill(S['hands'], who=b.hands_who or b.who or '', thing=seen_name(sc, b.hands), frame=frame)))
        else:
            ka = key_hand_act(sc, b) if cls not in ('insert', 'pov') and b.size in ('chest', 'close', 'tight') else None
            if ka:
                sc.checks.append((where, 'F-SEEN', fill(L['v354']['seen_check_key'], who=b.who, t=fmt_t(ka[1]) if ka[1] is not None else '-',
                                                        act=ka[0][:80], frame=frame)))
        if b.look_thing and (cls not in SEEN_TWO or b.size not in ('medium', 'full', 'wide')):
            sc.checks.append((where, 'F-SEEN', fill(S['look'], thing=seen_name(sc, b.look_thing), frame=frame)))
    if beats and (sc.end_people or sc.end_things):
        b = beats[-1]
        cls = ANG[b.angle]['class']
        # 4.0 B42 (F5: the check fired again after its own advice was followed): everyone the last frame holds counts,
        # and a two-shot or depth shot at medium size or wider (the advice) holds the whole end image
        whole = cls in SEEN_TWO and b.size in ('medium', 'full', 'wide')
        present = frame_present(sc, b, ANG[b.angle])
        missing = [] if whole else [p for p in sc.end_people if p not in present]
        # only a person the last frame does not hold, an insert, or an end thing in a frame
        # tighter than medium raise it (a lost profile at medium with the partner soft at the edge holds both)
        if missing or cls == 'insert' or (sc.end_things and b.size not in ('medium', 'full', 'wide')):
            sc.checks.append(('shot %d' % (b.i + 1), 'F-SEEN', fill(S['end'], list=', '.join(sc.end_people + [seen_name(sc, k) for k in sc.end_things]),
                                                                   frame='%s %s' % (b.angle, b.size))))


def frame_present(sc, b, A):
    """4.0 B42 +: everyone the frame of shot b holds: the people appears_in finds and the animals of the beat the
    frame shows, only the people present in the shot's window (the blocking module), and at medium size or wider
    everyone present inside the set-up's field (frame_people)."""
    return frame_people(sc, b, A)


LIVE_CLOSER = ('chest', 'close', 'tight')


def live_size(sc, b, A, size, order):
    """2.4.0 (`shot_layout` live, the default): the engine's own size choice leans closer: the peak plays close (else
    tight) when its angle allows it; while fewer than 30 % of the story shots so far are chest or closer, a medium or
    full face shot of the size order goes to chest. A forced size never comes here (force wins; B-SIZE30 / B-PEAKSIZE)."""
    sizes = A.get('sizes') or ()
    if b.get('peak'):
        for z in ('close', 'tight'):
            if z in sizes:
                if z != size:
                    sc.fixes.append(('shot %d' % (b.i + 1), 'B-PEAKSIZE', 'a %s peak' % size, 'a %s peak (the peak plays close)' % z))
                return z
        return size
    if size in ('medium', 'full') and not b.get('_hand_medium'):
        done = [x for x in (sc.beats_all or []) if getattr(x, 'size', None) and x.i < b.i
                and not x.get('opener') and x.angle != 'opener']
        closer = sum(1 for x in done if x.size in LIVE_CLOSER)
        if closer < 0.3 * (len(done) + 1) and 'chest' in sizes and 'chest' in order:
            sc.fixes.append(('shot %d' % (b.i + 1), 'B-SIZE30', 'a %s shot' % size,
                             'a chest shot (under 30 % of the shots so far are chest or closer)'))
            return 'chest'
    return size


def pick_rest(sc, b, prev, prev2):
    L = lib()
    ANG = dict(L['angles'])
    ANG.update(L['angles_forced'])
    A = ANG[b.angle]
    f = b.force
    # size
    bs = L['beats'][b.type]['sizes']
    order = [z for z in bs if z in A['sizes']] + [z for z in A['sizes'] if z not in bs]
    if b.lines:
        order = [z for z in order if z in ('medium', 'chest', 'close', 'tight')] or order
        fw_ = b.get('fwho') or b.who
        if any(x != fw_ for x in seen_need(sc, b)) and A['class'] not in SPEAK_TWO:
            # a second speaker in a single's frame needs room: medium or chest, never a close-up
            order = [z for z in order if z in ('medium', 'chest')] or [z for z in A['sizes'] if z in ('medium', 'chest', 'full')] or order
    # F-SEEN no longer reorders the sizes (a CHECK only, seen_check); a key act made with the hands or a prop (the
    # turn's `by`, a peak's `by`) is framed at medium or wider when the writer forced no size
    b['_hand_medium'] = False
    if not f.get('size') and A['class'] not in ('insert', 'pov', 'wide', 'high') and key_hand_act(sc, b):
        order = ['medium'] + [z for z in order if z == 'full']
        b['_hand_medium'] = True
    if f.get('setup') and f.get('setup') not in sc.setups:
        sc.checks.append(('shot %d' % (b.i + 1), 'F-FORCE', 'force.setup "%s" is not a set-up of this place, so the script '
                          'chose one; the set-ups are %s' % (f['setup'], ', '.join(sc.setup_keys))))
    if is_action(sc, b):
        frag = [z for z in order if not (z in ('full', 'wide') and A['class'] in ('side', 'profile', 'two', 'face', 'depth'))]
        order = frag or order
    if b.i - (1 if sc.beats_all and sc.beats_all[0].get('opener_shot') else 0) < 2 and sc.place.get('card'):
        near = [z for z in order if z not in ('wide', 'full')]
        order = near or order
    size = None
    for z in order:
        if prev and prev.who == b.who and prev.size == z and abs(ANG[prev.angle]['deg'] - A['deg']) < 30 and b.cut != 'jump':
            continue
        if b.last and z == 'wide':
            continue
        size = z
        break
    size = f.get('size') if f.get('size') in L['sizes'] else (size or order[0])
    if not f.get('size') and engine_cuts(sc.spec) and not b.get('opener') and b.who is not None \
            and A['class'] not in ('insert', 'pov', 'wide', 'high'):
        size = live_size(sc, b, A, size, order)
    if b.who is None and A['class'] not in ('insert', 'wide') and not f.get('size'):
        size = 'full' if 'full' in A['sizes'] else size    # a scene with no people frames its things whole
    if b.angle == 'pov' and b.thing and (b.type in ('reveal', 'detail', 'handover') or not b['with']) and not f.get('size'):
        size = 'insert'
    if b.last and size == 'wide' and not f.get('size') and 'F-CARD' not in sc.keep:
        sc.fixes.append(('shot %d' % (b.i + 1), 'F-CARD', 'a wide last shot', 'a medium last shot'))
        size = 'medium'
    op = sc.opener if b.get('opener') else None
    if op:
        size = 'wide'       # the opener is a 0.5 s wide of the whole place
    b.size = size
    refresh_on(sc, b)
    # set-up
    if op and op.get('setup') in sc.setups and op['setup'] not in (b.get('excl_setups') or ()):
        b.setup = op['setup']
    else:
        fs = f.get('setup') if f.get('setup') in sc.setups else None
        b.setup = fs or pick_setup(sc, b, prev, prev2)
        if fs and wide_class(sc, b):
            ok_w, why_w = wide_fit(sc, b, fs)
            if not ok_w and getattr(sc, 'rewrite', 'fix') == 'advise':
                # intent first: the forced set-up stays; the wide rule is ADVICE
                advice_add(sc, 'shot %d' % (b.i + 1), 'F-WIDE', 'force.setup %s for a %s %s' % (fs, b.angle, b.size),
                           'the wide rule would move it (%s); kept as forced' % '; '.join(why_w[:2]))
            elif not ok_w:
                # no shot of the film repeats the card picture: the wide rule wins over a forced
                # set-up of a wide (a set-up of the rule, else the shot is tightened below)
                b['_wide_search'] = True
                alt = pick_setup(sc, b, prev, prev2)
                b['_wide_search'] = False
                if alt != fs and wide_fit(sc, b, alt)[0] and geo_ok(sc, b, alt)[0]:
                    sc.fixes.append(('shot %d' % (b.i + 1), 'F-WIDE', 'force.setup %s for a %s %s (%s)' % (fs, b.angle, b.size, '; '.join(why_w[:2])),
                                     'set-up %s: the wide rule (no shot repeats the card picture) wins over the forced set-up' % alt))
                    b.setup = alt
    fix_sees(sc, b)
    if not op:
        tighten_wide(sc, b, prev, prev2)
    # view
    if op and op.get('view') in L['views']:
        b.view = op['view']
    else:
        b.view = f.get('view') if f.get('view') in L['views'] else pick_view(sc, b, prev)
    # height
    b.height = f.get('height') if f.get('height') in L['heights'] and f.get('height') != 'status' else pick_height(sc, b, prev, prev2)
    b['_wide'] = wide_class(sc, b)      # the first wide of the generation is high


VIS_NEED = {'face': 'face', 'shoulder': 'face', 'depth': 'face', 'through': 'face', 'low': 'face',
            'profile': 'side', 'two': 'side', 'side': 'side', 'back': 'back'}
VIS_WORD = {'face': 'face', 'front': 'face', 'three_quarter': 'face', 'three-quarter': 'face', 'side': 'side',
            'profile': 'side', 'back': 'back', 'behind': 'back'}


def setup_sees(sc, k):
    """a set-up's `sees` (or `faces`): whose face it sees from where people stand. A list of tags (their faces),
    or {"faces": [...], "profiles": [...], "backs": [...], "side": text} or {tag: face|side|back}. None when nothing is
    written. 4.0: the spec's own `sees` for that set-up ({"C": ["@tom"]}) wins over the bible's; a person the
    set-up does not list is unknown (the plan computes the view), never "unseen"."""
    s = sc.setups.get(k) or {}
    ss = sc.spec.get('sees') if isinstance(sc.spec.get('sees'), dict) else {}
    v = ss.get(k) if ss.get(k) is not None else (s.get('sees') if s.get('sees') is not None else s.get('faces'))
    if v is None:
        return None
    out = {}
    if isinstance(v, str):
        v = [v]
    if isinstance(v, list):
        for t in v:
            if isinstance(t, str):
                out[t] = 'face'
        return out
    if isinstance(v, dict):
        for key, kind in (('faces', 'face'), ('face', 'face'), ('profiles', 'side'), ('profile', 'side'),
                          ('backs', 'back'), ('back', 'back')):
            lst = v.get(key)
            if isinstance(lst, str):
                lst = [lst]
            for t in lst or []:
                if isinstance(t, str):
                    out[t] = kind
        for t, val in v.items():
            if isinstance(t, str) and t.startswith('@') and isinstance(val, str):
                out[t] = VIS_WORD.get(val.lower(), 'face')
        return out
    return None


def vis_need(sc, b):
    """(what the shot needs to see, of whom): a face shot needs the face, a profile the side, a lost profile the back;
    the frame's own subject; a POV needs the face of the person it looks at."""
    ANG = dict(lib()['angles'], **lib()['angles_forced'])
    cls = ANG.get(b.angle, {}).get('class')
    if cls == 'pov':
        pt = b.get('pov') or (('person', b['with']) if b['with'] and not (b.thing and (b.type in ('reveal', 'detail', 'handover'))) else None)
        if pt and pt[0] == 'person':
            return 'face', pt[1]
        return None, None
    if b.angle == 'opener':
        return None, None
    return VIS_NEED.get(cls), (b.get('fwho') or b.who)


def sees_of(sc, b, k, tag):
    """How set-up k sees tag in shot b: 'face' | 'side' | 'back' | 'unseen', or None (unknown, no constraint). A view
    written by hand (the spec's or the set-up's `sees`) is an override; else the plan computes it."""
    h = hand_sees(sc, k, tag)
    if h is not None:
        return h
    if getattr(b, 'angle', None) == 'reflection' and (sc.setups.get(k) or {}).get('mirror'):
        return 'face'       # the face is seen in the mirror the set-up looks into
    blk = sc.blk
    if blk and tag in blk.tags and k in blk.setups:
        return VIS_OF.get(blk.sees(k, tag, blk_mid(sc, b, tag)), 'face')
    return None


def sees_ok(sc, b, k):
    need, tag = vis_need(sc, b)
    if not need:
        return True
    seen = sees_of(sc, b, k, tag)
    if seen is None:
        return True
    if need == 'face':
        return seen == 'face'
    if need == 'side':
        return seen in ('face', 'side')
    return seen != 'face'


def fix_sees(sc, b):
    """When no set-up sees the subject's face, the shot turns to what the set-up does see: a lost profile from
    behind, a profile from the side (F-SEES). A forced set-up or angle stays, with a tip."""
    if sees_ok(sc, b, b.setup):
        return
    req = seen_need(sc, b)
    if (b.get('fwho') or b.who) in req and sc.blk and speakers_seen(sc, b, b.setup, req) and not hand_sees(sc, b.setup, b.get('fwho') or b.who):
        return      # every speaker of the shot is seen (a profile is seen): the frame holding them stays
    need, tag = vis_need(sc, b)
    seen = sees_of(sc, b, b.setup, tag) or 'unseen'
    if b.force.get('setup') or b.force.get('angle'):
        # the tip says what the forced angle needs and what the set-up sees
        S = lib()['v40_auto']['sees']
        sc.tips.append(fill(S.get(need) or S['face'], n=b.i + 1, k=b.setup, tag=tag, angle=b.angle.replace('_', ' '),
                            seen=S['seen'].get(seen, seen)))
        b.sees_forced = True
        return
    if need == 'back':
        return
    L = lib()
    ANG = dict(L['angles'], **L['angles_forced'])
    new = 'profile' if seen == 'side' else 'lost_profile'
    ex = b.get('excl_angles') or ()
    if tag in seen_need(sc, b):
        new = 'profile'     # a speaker turns to a profile first; a back view only when nothing else fits
    # the plan decides between the two (the one the set-up can shoot for these positions), and an angle the lint
    # excluded for this shot is not chosen again
    opts = [x for x in (new, 'lost_profile' if new == 'profile' else 'profile') if x not in ex]
    good = [x for x in opts if geo_ok(sc, b, b.setup, x)[0]]
    pv = sc.beats_all[b.i - 1] if b.i > 0 and b.i - 1 < len(sc.beats_all) else None
    if pv is not None and pv.who == b.who and b.cut != 'jump':
        # the rewrite keeps the variety rule (never the shot before's angle on the same subject):
        # the other view first, then a view that needs no face (from above, the wide), the same angle only last
        good = [x for x in good if x != pv.angle] + [x for x in good if x == pv.angle]
        opts = [x for x in opts if x != pv.angle] + [x for x in opts if x == pv.angle]
        if (good and good[0] == pv.angle) or (not good and opts and opts[0] == pv.angle):
            alt = [x for x in ('high_down', 'wide_small') if x not in ex and x != pv.angle and x in ANG and
                   geo_ok(sc, b, b.setup, x)[0] and not (b.lines and ANG[x].get('class') == 'wide')]
            if alt:
                good = alt + good
    if good:
        new = good[0]
    elif opts:
        new = opts[0]
    else:
        return
    A2 = ANG[new]
    old = b.angle
    b.angle = new
    b.fwho, b.fnear = frame_pair(sc, b, new)
    if b.size not in A2['sizes']:
        b.size = A2['sizes'][0]
        refresh_on(sc, b)
    M = L['moves'].get(b.move, {})
    if (M.get('classes') and A2['class'] not in M['classes']) or M.get('pov_only'):
        b.move = 'locked' if sc.regime == 'static' else ('glide_along' if sc.regime == 'smooth' else 'sidestep')
    sc.fixes.append(('shot %d' % (b.i + 1), 'F-SEES', '%s on %s from set-up %s, which sees %s %s'
                     % (old, tag, b.setup, tag, 'from behind' if seen in ('back', 'unseen') else 'in profile'), new))


def setup_world(sc, k):
    s = sc.setups[k]
    return (float(sc.place.get('card_facing', 0)) + float(s.get('facing', 0))) % 360


def sun_rel(sc, k):
    sun = sc.place.get('sun')
    if not isinstance(sun, dict) or 'az' not in sun:
        return None
    r = (float(sun['az']) - setup_world(sc, k) + 540) % 360 - 180
    return r


FACE_EN = re.compile(r"\b(?:eyes?|glances?|glancing|glanced|looks?|looking|looked|stares?|staring|gaze|gazes|face(?!\s+to\s+face)|"
                     r"mouth|lips|brows?|blinks?|smiles?|frowns?|winces?|swallows?)\b(?<!\bface to face)", re.I)
# a clause is a face event only when its head is the face (the look, the eyes, the turn of the head),
# and nothing physical follows it ("... looks down at the chain and touches the padlock" stays where it is)
FACE_HEAD_EN = re.compile(r"^\s*(?:(?:@[\w-]+|he|she|they|it|his|her|their|its|the\s+\w+(?:\s+\w+)?|[A-Z][\w-]*)(?:['’]s)?\s+)?"
                          r"(?:(?:\w+ly|still|just|only|then|now|and|slowly|again|finally)\s+)*"
                          r"(?:turns?\s+(?:(?:his|her|their|its)\s+head\s+(?:and\s+|to\s+)?|round\s+(?:and\s+|to\s+)?|to\s+))?"
                          r"(?:(?:\w+ly|still|just|only|then|now|and|slowly|again|finally)\s+)*(?:(?:his|her|their|its)\s+)?$", re.I)
FACE_ACT_EN = re.compile(r"\b(?:and|then)\s+(?:\w+ly\s+)?(?!(?:looks?|glances?|stares?|gazes?|smiles?|blinks?|frowns?|winces?|"
                         r"swallows?|nods?|shakes\s+(?:his|her|their)\s+head|turns?\s+(?:his|her|their)\s+head|then|away|back|"
                         r"down|up|again)\b)[a-z]+(?:s|es)\b", re.I)
FACE_ZH = re.compile(r'眼|目光|看|望|瞥|脸|嘴|唇|眉|眨|笑|皱')


def face_events(sc, b, dedupe=True):
    """the face events of shot b: [(who, t, kind, src)] for an eye or face leak, a turn of the acting
    task and a timed look in the beat's own words (lines are the speakers', seen_need), each at its second."""
    blk = sc.blk
    if not blk or b.ts is None or b.angle == 'opener':
        return []
    out = []
    ts, te = float(b.ts), float(b.te)
    av = getattr(sc, 'av', None) or {}
    for d in av.get('beats') or []:
        w, lk = AC._leak_of(d)
        if w and lk and w in blk.tags:
            en = canon(lk) if isinstance(lk, dict) else (lk or '')
            zh = T(lk, 'zh') if isinstance(lk, dict) else ''
            if FACE_EN.search(en if not RX['han'].search(en) else '') or FACE_ZH.search(zh or (en if RX['han'].search(en) else '')):
                t = AC.act_time(en) if en else None
                t = AC.act_time(zh) if t is None and zh else t
                if t is not None and ts <= t < te:
                    out.append((w, t, 'leak', d))
        tn = d.get('turn')
        if d.get('i') == b.i and isinstance(tn, dict) and isinstance(tn.get('t'), (int, float)) and d.get('actor') in blk.tags \
                and ts <= tn['t'] < te:
            out.append((d['actor'], float(tn['t']) + 0.3, 'turn', d))
    for tg in blk.tags:
        if tg in blk.groups:
            continue
        for k in blk.kf.get(tg, []):
            if k['kind'] == 'turn' and ts <= k['t0'] < te and not (k.get('raw') or {}).get('_synth'):
                out.append((tg, k['t0'] + 0.3, 'bturn', k))     # the writer's turn: seen where it lands (a penalty only)
    do_c = b.do_c or ''
    if do_c and not RX['han'].search(do_c):
        present = [p for p in blk.present(ts, max(te, ts + 0.01)) if p in sc.people]
        for cl in re.split(r'[;]|\.(?:\s|$)', do_c):
            ins = instants(cl)
            if not ins:
                continue
            tail = cl[ins[0][2]:]
            m = FACE_EN.search(tail)
            if not m:
                continue
            refs = person_refs(sc, tail[:m.start()], present)
            who = refs[-1][1] if refs else b.who
            if who in blk.tags and ts <= ins[0][0] < te:
                # only a clause whose head is the face moves with F-FACE ('look'); a physical
                # action that merely mentions the face, or a look tied to an action, is weighed but never moved
                head = bool(FACE_HEAD_EN.match(tail[:m.start()])) and not FACE_ACT_EN.search(tail[m.end():])
                out.append((who, ins[0][0], 'look' if head else 'lookact', cl.strip()))
    if not dedupe:
        return out
    seen = set()
    res = []
    for e in out:
        key = (e[0], round(e[1], 1))
        if key not in seen:
            seen.add(key)
            res.append(e)
    return res


def face_back(sc, b, k, dedupe=True):
    """the face events of shot b that set-up k sees from behind."""
    blk = sc.blk
    return [e for e in face_events(sc, b, dedupe) if blk.at(e[0], e[1])['present'] and blk.sees(k, e[0], e[1]) == 'back']


def own_clause(clause, who, lang):
    """2.2.0: a clause moved into another shot names its owner: the first pronoun becomes the @tag ("at 7s his mouth
    tightens" -> "at 7s @teo's mouth tightens", "她的嘴" -> "@ines 的嘴"), so it never reads as the new shot's person."""
    if not clause or not who or who in clause:
        return clause
    if lang == 'zh':
        m = re.search(r'(?<!其)(他们的|她们的|他的|她的|他们|她们|他|她)', clause)
        if not m:
            return clause
        rep = (who + ' 的') if m.group(1).endswith('的') else (who + ' ')
        return clause[:m.start()] + ' ' + rep + clause[m.end():]
    m = re.search(r"\b(he|she|they|his|her|their)\b", clause, re.I)
    if not m:
        return clause
    w = m.group(1).lower()
    nx = re.match(r"\s+([a-z]+)", clause[m.end():], re.I)
    poss = w in ('his', 'their') or (w == 'her' and nx and nx.group(1).lower() not in ('the', 'a', 'an', 'to', 'at', 'and', 'on', 'in'))
    return clause[:m.start()] + (who + "'s" if poss else who) + clause[m.end():]


def move_face_events(sc, beats):
    """a face event left on a back (a forced set-up, or none sees it) moves to the next shot that sees
    that face in its frame: a timed look of the beat's own words is said there at its first second, a leak's second
    moves there (WHO PLAYS WHAT and the cue read the same text); a NOTE says so."""
    blk = sc.blk
    if not blk:
        return
    for b in beats:
        if b.setup not in blk.setups:
            continue
        for who, t, kind, src in face_back(sc, b, b.setup, dedupe=False):
            if kind == 'bturn':
                continue        # the plan's own turn stays at its second (the set-up choice weighs it)
            if kind == 'lookact':
                # a physical action never moves (the chain went round him after the padlock)
                sc.checks.append(('shot %d' % (b.i + 1), 'B-FACEBACK', 'the look of %s at %s s comes with a physical action '
                                  'in a shot that sees %s from behind; it stays at its second' % (who, fmt_t(t), who)))
                continue
            nxt = None
            for c in beats[b.i + 1:]:
                if c.setup not in blk.setups or c.angle in ('pov', 'opener'):
                    continue
                tt = float(c.ts) + 0.5
                m_ = shot_modes(sc, c) or {}
                if m_.get(who) in ('subject', 'sharp') and blk.sees(c.setup, who, tt) in ('front', 'three_quarter', 'profile'):
                    nxt = c
                    break
            if not nxt:
                sc.checks.append(('shot %d' % (b.i + 1), 'B-FACEBACK', '%s at %s s (%s) falls in a shot that sees %s from '
                                  'behind and no later shot shows that face' % (kind, fmt_t(t), who, who)))
                continue
            t2 = float(nxt.ts) + 0.5
            if kind == 'look':
                cl = src
                new_cl = own_clause(re.sub(r'\bat \d+(?:\.\d+)?\s?s\b', 'at %ss' % fmt_t(t2), cl, count=1), who, 'en')
                for x in (b,):
                    for lg in ('en', 'zh'):
                        pass
                d0 = b.get('do')
                if isinstance(d0, dict):
                    en = d0.get('en') or ''
                    if cl in en:
                        d0 = dict(d0, en=en.replace(cl, '').replace(' ; ', '; ').strip(' ;'))
                        b['do'] = d0
                        b.do_c = d0['en']
                        nd = nxt.get('do')
                        nd = dict(nd) if isinstance(nd, dict) else {'en': nd or '', 'zh': ''}
                        nd['en'] = (nd.get('en') or '').rstrip(' .;') + '; ' + new_cl
                        zh_ = d0.get('zh') or ''
                        mz = re.search(r'[；;]?\s*' + re.escape(fmt_t(t)) + r'秒时[^；;。]*', zh_)
                        if mz:
                            d0['zh'] = (zh_[:mz.start()] + zh_[mz.end():]).strip('；; ')
                            b.do_z = d0['zh']
                            cz = own_clause(mz.group(0).lstrip('；; ').replace(fmt_t(t) + '秒时', fmt_t(t2) + '秒时', 1), who, 'zh')
                            nd['zh'] = (nd.get('zh') or '').rstrip('。；; ') + '；' + cz
                            nxt.do_z = nd['zh']
                        nxt['do'] = nd
                        nxt.do_c = nd['en']
                elif isinstance(d0, str) and cl in d0:
                    b['do'] = d0.replace(cl, '').strip(' ;')
                    b.do_c = b['do']
                    nxt['do'] = (nxt.get('do') if isinstance(nxt.get('do'), str) else canon(nxt.get('do')) or '').rstrip(' .;') + '; ' + new_cl
                    nxt.do_c = nxt['do']
            elif kind == 'leak':
                lk0 = src.get('leak')
                rep = lambda x: re.sub(r'(\d+(?:\.\d+)?)(\s?s\b|秒)', lambda m: fmt_t(t2) + m.group(2), x, count=1) if isinstance(x, str) else x
                avb = (getattr(sc, 'av', None) or {}).get('beats') or []
                tgt_d = next((d for d in avb if d.get('i') == nxt.i), None)
                if tgt_d is None or (tgt_d.get('leak') and tgt_d.get('leak') != lk0):
                    sc.checks.append(('shot %d' % (b.i + 1), 'B-FACEBACK', 'leak at %s s (%s) falls in a shot that sees %s '
                                      'from behind; shot %d already carries a leak' % (fmt_t(t), who, who, nxt.i + 1)))
                    continue
                if isinstance(lk0, dict):
                    new_lk = {k_: (rep(v) if k_ in ('en', 'zh') else ({x: rep(y) for x, y in v.items()} if isinstance(v, dict) else rep(v)) if k_ == 'text' else v)
                              for k_, v in lk0.items()}
                else:
                    new_lk = rep(lk0)
                if isinstance(new_lk, dict) and not new_lk.get('who') and src.get('actor') and src.get('actor') != tgt_d.get('actor'):
                    new_lk = {'who': src.get('actor'), 'text': new_lk}
                for d in avb:
                    if d.get('leak') is lk0 or d.get('leak') == lk0:
                        d['leak'] = None
                tgt_d['leak'] = new_lk
            elif kind == 'turn':
                d = src
                tgt_d = next((x for x in (getattr(sc, 'av', None) or {}).get('beats') or [] if x.get('i') == nxt.i), None)
                if tgt_d is None or tgt_d.get('turn') or tgt_d.get('actor') != d.get('actor'):
                    sc.checks.append(('shot %d' % (b.i + 1), 'B-FACEBACK', 'the turn at %s s (%s) falls in a shot that sees %s '
                                      'from behind; the next shot that sees the face plays another task' % (fmt_t(t), who, who)))
                    continue
                tgt_d['turn'] = dict(d['turn'], t=t2)     # the shot that sees the face plays the turn
                d['turn'] = None
            sc.fixes.append(('shot %d' % (b.i + 1), 'F-FACE', '%s of %s at %s s on a back' % (kind, who, fmt_t(t)),
                             'shot %d at %s s, where the face is seen' % (nxt.i + 1, fmt_t(t2))))


def eyeline_score(sc, b, k, prev):
    """shot b on B after shot prev on A whose target is B (a look, a line, the acting target): B's
    set-up stands 20-45 degrees off B's sightline to A, on the side that turns B's look the other way on screen from
    A's; never on the sightline (15 degrees or less)."""
    blk = sc.blk
    if not blk or prev is None or prev.setup not in blk.setups or k not in blk.setups or b.angle in ('pov', 'opener', 'insert'):
        return 0.0
    A_, B_ = (prev.get('fwho') or prev.who), (b.get('fwho') or b.who)
    if A_ not in blk.tags or B_ not in blk.tags or A_ == B_:
        return 0.0
    tgt = prev.get('face_to') or prev['with']
    if tgt != B_ and not (b['with'] == A_ or b.get('face_to') == A_):
        return 0.0
    t = float(b.ts) + 0.5
    sb_, sa_ = blk.at(B_, t), blk.at(A_, t)
    if not (sb_['present'] and sa_['present']):
        return 0.0
    su = blk.setups[k]
    sight = BK.bearing(BK.sub(sa_['xy'], sb_['xy']))
    off = abs(BK.wrap180(BK.bearing(BK.sub(su['at'], sb_['xy'])) - sight))
    v = 0.0
    if off <= 15:
        v -= 80
    elif 20 <= off <= 45:
        v += 25
    # the looks go opposite ways on screen
    pt = float(prev.ts) + 0.5
    spa, spb = blk.at(A_, pt), blk.at(B_, pt)
    if spa['present'] and spb['present']:
        psu = blk.setups[prev.setup]
        look_a = blk._rel(psu, spb['xy']) - blk._rel(psu, spa['xy'])
        look_b = blk._rel(su, sa_['xy']) - blk._rel(su, sb_['xy'])
        if abs(look_a) > 1 and abs(look_b) > 1:
            v += 15 if (look_a > 0) != (look_b > 0) else -40
    return v


def talk_turns(sc, beats, sb, blk):
    """two people who speak to each other are never written back to back: at a line, the speaker
    and the one spoken to face each other within 60 degrees on the plan; when one does not (and the writer gave that
    person no turn or move in the beat, nor a back turned on purpose), that person turns at the beat's start, with the
    line as the reason. [turn dicts]."""
    out = []
    own = [x for x in (sb.get('turns') or []) + (sb.get('moves') or []) if isinstance(x, dict)]
    lim = BK.lib()['v403']['backs_deg']
    oe = float(beats[0].te) if beats and beats[0].get('opener_shot') else 0.0
    done = set()
    for b in beats:
        if b.get('opener_shot') or not b.lines:
            continue
        back = gaze_back(b)
        for k, ((sp, line, how), (a, e)) in enumerate(zip(b.lines, b.windows or [])):
            vo = bool((b.line_vo or [False] * len(b.lines))[k]) if b.line_vo else False
            if vo or sp not in blk.tags:
                continue
            ad = b.get('to') if isinstance(b.get('to'), str) and b.get('to') != sp else (b['with'] if b['with'] != sp else None)
            if sp != b.who and b.who in blk.tags:
                ad = b.who
            if ad not in blk.tags:
                continue
            t = (float(a) + float(e)) / 2.0
            t0 = max(float(b.ts), oe)
            g_ = getattr(b, 'gz', None) or {}
            elsewhere = bool((g_.get('en') or g_.get('zh') or (None,))[0] in ('text', 'phone')) or bool(window_gaze(sc, b, sp)) \
                if sc.blk else False
            for me, other, role in ((sp, ad, 'speak'), (ad, sp, 'hear')):
                if (me, b.i) in done or me == back or (role == 'hear' and other == back):
                    continue
                if role == 'speak' and elsewhere:
                    continue        # the beat's own words send the line elsewhere (a window, a phone, a thing)
                s1, s2 = blk.at(me, t), blk.at(other, t)
                if not (s1['present'] and s2['present']) or s1['moving'] or s2['moving'] or not s1['xy'] or not s2['xy']:
                    continue
                if blk._entering(me, t) or blk._entering(other, t) or blk.at(other, float(b.ts))['moving']:
                    continue
                sp_ = blk.spots.get(s1['spot']) or {}
                words_ = ' '.join([sp_.get('en') or '', sp_.get('zh') or ''] if sp_ else
                                  [blk._loc(s1['xy'], None) or ''])     # both languages: the EN and ZH builds choose alike
                if blk.pose(me, t) in ('sits', 'lies', 'kneels', 'crouches') or \
                        re.search(r'\bseat(?:ed)?\b|\bsits?\b|\bsitting\b|\bbench\b|\bchair\b|\bsofa\b|\bbed\b|\bstool\b|'
                                  r'座|椅|凳|床|沙发|坐', words_, re.I):
                    continue        # a seated person turns the head, not the body
                if BK.dist(s1['xy'], s2['xy']) < 0.2:
                    continue
                off = abs(BK.wrap180(BK.bearing(BK.sub(s2['xy'], s1['xy'])) - (s1['faces'] or 0.0)))
                if off <= lim:
                    continue
                if any(x.get('who') == me and float(b.ts) - 0.01 <= float(x.get('t', x.get('t0', -1)) or 0) < float(b.te)
                       and not (x.get('_reason') and x.get('_with') != other) for x in own):
                    continue
                done.add((me, b.i))
                if sc.spec.get('quick') is True:
                    # An addressee is not a direction to turn. Respect an authored facing
                    # until a new explicit move/turn, including a deliberately averted reply.
                    authored = sc.spec.get('blocking') or {}
                    origin = (authored.get('start') or {}).get(me)
                    locked = isinstance(origin, dict) and origin.get('faces') is not None
                    for key in ('moves', 'turns'):
                        locked = locked or any(isinstance(x, dict) and x.get('who') == me and
                                               x.get('faces') is not None and not x.get('_synth') and
                                               float(x.get('t', x.get('t0', 0)) or 0) <= t
                                               for x in authored.get(key) or [])
                    if locked:
                        note = ('shot %d' % (b.i + 1), 'B-BACKS', '%s is facing away from %s. Explicit facing kept; '
                                'check the eyeline and mouth visibility.' % (me, other))
                        if note not in sc.checks:
                            sc.checks.append(note)
                        done.add((me, b.i))
                        continue
                done.add((me, b.i))
                out.append({'who': me, 'faces': other, 't': round(t0, 2), '_synth': True, '_reason': role, '_with': other})
    return out


def one_facing(sc, beats):
    """one facing per person per shot. The frame's subject faces, in this order, the beat's `to`, the
    blocking turn inside the shot, the addressee of their line; FRAME's face words, the acting cue and the line's
    addressee are written from it, and a turn of this shot that faces elsewhere is not printed in the shot's MOVE."""
    blk = sc.blk
    if not blk:
        return
    av = getattr(sc, 'av', None) or {}
    for b in beats:
        b.face_to = None
        w = b.get('fwho') or b.who
        if w not in blk.tags or b.angle in ('opener', 'pov') or b.setup not in blk.setups:
            continue
        pres = blk.present(b.ts, max(b.te, b.ts + 0.01))
        cand = []
        to = b.get('to') if isinstance(b.get('to'), str) else None
        if to and to != w and to in pres:
            cand.append(to)
        for d in av.get('beats') or []:
            if d.get('i') == b.i and d.get('actor') == w and d.get('target_src') in ('to', 'with', 'turn') and d.get('target') in pres:
                cand.append(d['target'])     # the partner the task plays to, or the person the blocking turn faces
        for k in blk.kf.get(w, []):
            if k['kind'] == 'turn' and float(b.ts) <= k['t0'] < float(b.te):
                f = (k.get('raw') or {}).get('faces')
                if not (isinstance(f, str) and f in pres):
                    f = blk._face_words(w, k['t0'] + 0.01)     # a turn to a spot or a mark faces whoever stands there
                if isinstance(f, str) and f in pres and f != w:
                    cand.append(f)
        for ln in av.get('lines') or []:
            if ln.get('beat') == b.i and ln.get('speaker') == w and ln.get('addressee') in pres:
                cand.append(ln['addressee'])
        if not cand:
            continue
        b.face_to = cand[0]
        g = getattr(b, 'gz', None) or {}
        gl = g.get(sc.lang)
        if w in req_speakers(sc, b) and window_gaze(sc, b, w):
            b.face_to = None
            continue        # a line said to the window faces the window
        if not (gl and gl[0] in ('text', 'phone')) and not gaze_back(b):
            b.toward = sc.label(b.face_to)
        for d in av.get('beats') or []:
            if d.get('i') == b.i and d.get('actor') == w and d.get('target') != b.face_to and d.get('target_src') not in ('to',):
                d['target'] = b.face_to
                d['target_src'] = 'facing'


WIDE_SIZES = ('full', 'wide')
HAND_NOUN_EN = re.compile(r"\b(?:hands?|fingers?|palms?|fists?|thumbs?|wrists?|knuckles?)\b", re.I)
HAND_NOUN_ZH = re.compile(r'手|指|掌|拳|腕')
FACE_OBJ_EN = re.compile(r"\s*(?:(?:his|her|their|its|the|a)\s+)?(?:chin|head|eyes?|gaze|brows?|face|lids?|mouth|lips?|jaw|shoulders?)\b", re.I)


def size_kept(b):
    """the shot's size is the writer's (force.size) or the medium a hand act needs: no rule tightens it."""
    return bool((b.force or {}).get('size') == b.size or (b.get('_hand_medium') and b.size == 'medium'))


def hand_act(text):
    """True when an act is made with the hands or a prop. 2.2.0: an English act is read by the classifier
    higgsfield-acting-director-skill uses too (AC.act_kind: the verb's object and subject decide; "her mouth lifts" is
    a face act, "his shuffling hand stops" a hand act), so both skills ask the same size for a peak; a Chinese act
    alone keeps the word lists."""
    if not text:
        return False
    if re.search(r'[A-Za-z]{3,}', text) and not RX['han'].search(text):
        return AC.act_kind(re.sub(r'^\s*at\s+\d+(?:\.\d+)?\s*s\b,?\s*', '', text)) == 'hand'
    if not RX['han'].search(text):
        return False
    if any(not FACE_OBJ_EN.match(text, m.end()) for m in RX['hands_en'].finditer(text)) or RX['hands_zh'].search(text):
        return True
    # a hand noun counts unless the act is the eyes' or the face's ("his eyes drop to the shirt in his hands")
    eyes = re.match(r"\s*(?:at\s+\d+(?:\.\d+)?\s*s\s*,?\s*)?(?:his|her|their|the)\s+(?:eyes|gaze|look|lids|brows|chin|head|mouth|lips|jaw|face)\b",
                    text, re.I) or re.match(r'\s*(?:\d+(?:\.\d+)?秒时?，?)?[^，。；]{0,4}?(?:目光|眼睛|视线|眼神)', text)
    return bool(not eyes and (HAND_NOUN_EN.search(text) or HAND_NOUN_ZH.search(text)))


def key_hand_act(sc, b):
    """(the act's words, its second) of the beat's key act that falls in shot b when it is a hand or prop act: the
    turn's `by` at its second, the `by` of a peak beat; None otherwise."""
    if b.who is None or b.angle in ('opener',) or b.get('opener_shot'):
        return None
    out = []
    tn = b.get('turn')
    if isinstance(tn, dict) and tn.get('by'):
        t = tn.get('t')
        if not (isinstance(t, (int, float)) and not isinstance(t, bool)):
            t = AC.act_time(canon(tn['by']) + ' ' + T(tn['by'], 'zh'))
        out.append((tn['by'], t))
    if b.get('peak') and b.get('by'):
        out.append((b['by'], AC.act_time(canon(b['by']) + ' ' + T(b['by'], 'zh'))))
    for v, t in out:
        inside = (float(b.ts) - 0.01 <= float(t) < float(b.te)) if t is not None else not b.part
        zh = T(v, 'zh') if isinstance(v, dict) else ''
        en = canon(v)
        # the English act decides when there is one (as higgsfield-acting-director-skill reads it); the Chinese only stands alone
        if inside and (hand_act(en) if re.search(r'[A-Za-z]{3,}', en or '') else hand_act(zh)):
            return canon(v), t
    return None


ACT_LOOK_EN = re.compile(r"\s*(?:at\s+\d+(?:\.\d+)?\s*s\s*,?\s*)?(?:@\w+'s\s+|(?:his|her|their|the)\s+)(?:eyes|gaze|look|lids|brows|"
                         r"chin|head|mouth|lips|jaw|face)\b", re.I)
ACT_LOOK_VERB_EN = re.compile(r"\b(?:looks?|looking|stares?|staring|glances?|glancing|gazes?|gazing|watch(?:es|ing)?|peers?|"
                              r"peering|nods?|nodding|smiles?|smiling|frowns?|frowning|winces?|wincing|blinks?|blinking)\b", re.I)
ACT_LOOK_ZH = re.compile(r'\s*(?:\d+(?:\.\d+)?秒时?，?)?[^，。；]{0,6}?(?:目光|眼睛|视线|眼神|脸|嘴|下巴|眉)')
ACT_LOOK_VERB_ZH = re.compile(r'看着|看向|望着|望向|盯着|瞥|点头|点了一下头|笑了|皱眉')
ACT_NOT_HAND_ZH = re.compile(r'扶手|对手|帮手|选手|水手|歌手|凶手|助手|新手|老手|高手|手下|手续|手艺|手段')


def act_side(en, zh):
    """2.4.2: 'hand' or 'face' for one act read in both languages (the English decides when it says hand or face, as
    higgsfield-acting-director-skill reads it; else a look at the head of the clause is a face act; else the Chinese
    word lists); None when neither says (a body move, a thing that moves by itself)."""
    en = en if re.search(r'[A-Za-z]{3,}', en or '') and not RX['han'].search(en or '') else ''
    zh = zh if RX['han'].search(zh or '') else ''
    if en:
        # a look or a face act anywhere in the act wins over its hands ("he looks at her and sets the cup down")
        if ACT_LOOK_EN.match(en) or ACT_LOOK_VERB_EN.search(en):
            return 'face'
        k = AC.act_kind(re.sub(r'^\s*at\s+\d+(?:\.\d+)?\s*s\b,?\s*', '', en))
        if k in ('hand', 'face'):
            return k
    if zh:
        if ACT_LOOK_ZH.match(zh) or ACT_LOOK_VERB_ZH.search(zh):
            return 'face'
        if hand_act(ACT_NOT_HAND_ZH.sub('', zh)):
            return 'hand'
    return None


def shot_hand_act(sc, b):
    """2.4.2 (`insert_move` "hands", the default): (the act's words, its second) when what shot b shows inside its own
    seconds is a hand or prop act, so its unmoved handheld frame drifts down to the hands, never in on a face. The
    shot's key act decides when one falls inside it (the turn's `by`, the `by` of a peak); else its timed acts inside
    [ts, te) (the do's timed clauses, the events carried in, by, lands, leak): one hand act and no face act. None for a
    shot with a line, a face act inside it, no timed act, the opener or nobody (the face drift stays)."""
    if b.who is None or b.angle in ('opener',) or b.get('opener_shot') or b.lines:
        return None
    if sc.is_animal(b.who) or on_swapped(sc, b) or sc.is_animal(b.get('fwho') or b.who):
        return None     # an animal has no hands; a frame turned to another face (force.on) reads that face, not these acts
    ts, te = float(b.ts), float(b.te)

    def inside(t):
        return t is not None and ts - 0.01 <= float(t) < te
    keys = []
    tn = b.get('turn')
    if isinstance(tn, dict) and tn.get('by'):
        t = tn.get('t')
        if not (isinstance(t, (int, float)) and not isinstance(t, bool)):
            t = AC.act_time(canon(tn['by']) + ' ' + T(tn['by'], 'zh'))
        keys.append((tn['by'], t))
    if b.get('peak') and b.get('by'):
        keys.append((b['by'], AC.act_time(canon(b['by']) + ' ' + T(b['by'], 'zh'))))
    keys = [(v, t) for v, t in keys if inside(t)]
    if keys:
        v, t = keys[-1]
        return (canon(v), t, T(v, 'zh')) if act_side(canon(v), T(v, 'zh')) == 'hand' else None
    acts = []
    zh_do = dict(timed_clauses(b.do_z or '')) if b.do_z else {}
    for t, txt in timed_clauses(b.do_c or ''):
        acts.append((txt, zh_do.get(t, ''), t))
    for k in ('by', 'lands', 'leak'):
        v = b.get(k)
        if isinstance(v, dict) and v.get('who') is not None:
            v = v.get('text') if v.get('text') else {x: y for x, y in v.items() if x in ('en', 'zh')}
        if not v:
            continue
        acts.append((canon(v), T(v, 'zh'), AC.act_time(canon(v) + ' ' + T(v, 'zh'))))
    sides = [(act_side(en, zh), en or zh, t, zh) for en, zh, t in acts if inside(t)]
    if any(s[0] == 'face' for s in sides):
        return None
    # the do's untimed opening (the situation the shot shows) vetoes a face act: "she looks at the keys" keeps the face
    lead = b.do_c or ''
    ins = instants(lead)
    lead = lead[:ins[0][1]] if ins else lead
    if lead and RX['han'].search(lead):
        lead_side = [act_side('', c) for c in re.split(r'[；;。]', lead) if c.strip()]
    else:
        lead_side = [act_side(c, '') for c in re.split(r'[;.]\s|;', lead) if c.strip()]
    if 'face' in lead_side:
        return None
    hands = [(w, t, zh) for s, w, t, zh in sides if s == 'hand']
    return hands[0] if hands else None


def act_thing(sc, b, ha):
    """2.4.2: the label of the shot's `thing` when its hand act (shot_hand_act) names it (its key, or the last word of
    its English name or tag, or the last two characters of its Chinese name or tag), else ''."""
    key = b.thing_key
    if not key or key not in sc.things or not ha:
        return ''
    th = sc.things.get(key) or {}
    en_w, zh_w = set([key.replace('_', ' ').lower()]), set()
    for f in ('name', 'tag'):
        v = th.get(f)
        if isinstance(v, dict):
            ws = re.sub(r'[^\w\s]', '', v.get('en') or '').split()
            if ws:
                en_w.add(ws[-1].lower())
            if v.get('zh'):
                zh_w.add(v['zh'][-2:])
    en_w.discard('')
    zh_w.discard('')
    txt, zh = ha[0] or '', (ha[2] if len(ha) > 2 else '') or ''
    if any(re.search(r'\b%s\b' % re.escape(w), txt, re.I) for w in en_w) or any(w in txt or w in zh for w in zh_w):
        return sc.label(key)
    return ''


def wide_class(sc, b, k=None):
    """a shot the model draws as a picture of the place: full or wide, two in depth, or a
    medium with three or more people in its frame (from set-up k). The opener, a POV and an insert are not."""
    if not sc.blk or b.angle in ('opener', 'pov') or b.size == 'insert':
        return False
    A = dict(lib()['angles'], **lib()['angles_forced']).get(b.angle) or {}
    if A.get('class') in ('insert', 'pov'):
        return False
    if b.size in WIDE_SIZES or b.angle == 'depth_two':
        return True
    if b.size != 'medium' or size_kept(b):
        return False        # a medium the writer forced, or one a hand act needs, frames the act, not the place
    k = k or b.setup
    if k not in sc.blk.setups:
        return False
    bd, ss, _ = where_inputs(sc, b, A)
    # the widest view of the size (one answer before and after the view is chosen)
    hf = max(BK.hfov_for(v, sc.aspect) for v in ((lib()['sizes'].get(b.size) or {}).get('views') or ['63']))
    modes = sc.blk.frame_modes(bd, k, hf, ss)
    n = sum(sc.blk.groups.get(p, 1) for p, m in modes.items() if m in ('subject', 'sharp', 'soft'))
    return n >= 3


def first_wide(sc, b):
    """no shot before b in this generation is a wide (the first wide is high)."""
    return not any(x.get('_wide') for x in (sc.beats_all or [])[:b.i])


def wide_fit(sc, b, k):
    """(ok, reasons) of set-up k for shot b by the wide rule (Blocking.wide_ok); ok for a shot that is no wide."""
    if not sc.blk or k not in sc.blk.setups or not wide_class(sc, b, k):
        return True, []
    return sc.blk.wide_ok(k, blk_shot(sc, b), first=first_wide(sc, b), view=b.get('view'))


def tighten_wide(sc, b, prev, prev2):
    """a wide whose best set-up breaks the wide rule (it would repeat the card picture or turn the
    card's order round) is tightened to chest-up: the size, and a two in depth or a wide angle becomes a three-quarter
    (over the shoulder when the partner can hold the other side), then the set-up, the view and the height again. A size,
    angle or set-up the spec forces stays (B-CARDVIEW is then a CHECK)."""
    if not sc.blk or not wide_class(sc, b):
        return False
    L = lib()
    ANG = dict(L['angles'], **L['angles_forced'])
    A = ANG[b.angle]
    ok, why = wide_fit(sc, b, b.setup)
    if A.get('view') in BK.lib()['v403']['wide']['long_views']:
        ok, why = False, why + ['a long-lens view']
    if ok:
        return False
    old = '%s %s from %s' % (b.angle, b.size, b.setup)
    if getattr(sc, 'rewrite', 'fix') == 'advise' and not size_kept(b) and any((b.force or {}).get(x) for x in ('setup', 'size', 'angle')):
        # intent first: a shot the writer forced (its set-up, size or angle) is not tightened by the wide rule
        advice_add(sc, 'shot %d' % (b.i + 1), 'F-WIDE', old,
                   'the wide rule would tighten it to chest-up (%s); kept as forced' % '; '.join(why[:2]))
        return False
    if size_kept(b):
        # the writer's forced size wins over the wide rule: the size and angle stay (pick_setup tried the rule's
        # set-ups first); B-CARDVIEW is then a CHECK naming the force
        sc.fixes.append(('shot %d' % (b.i + 1), 'F-WIDE', old + ' (' + '; '.join(why[:2]) + ')',
                         'kept: force.size %s wins over the wide rule' % b.size))
        return False
    if b.angle == 'depth_two' or A.get('class') in ('wide', 'high') or 'chest' not in A.get('sizes', []):
        alt = [a for a in ('ots', 'three_quarter', 'profile', 'lost_profile') if a in ANG and 'chest' in ANG[a]['sizes']
               and a not in (b.get('excl_angles') or ()) and (a != 'ots' or b['with'])]
        alt = [a for a in alt if geo_angle_any(sc, b, a)] or alt
        if not alt:
            return False
        b.angle = alt[0]
        b.fwho, b.fnear = frame_pair(sc, b, b.angle)
    b.size = 'chest'
    refresh_on(sc, b)
    fs = b.force.get('setup') if b.force.get('setup') in sc.setups else None
    b.setup = fs or pick_setup(sc, b, prev, prev2)
    fix_sees(sc, b)
    forced = [x for x in ('size', 'angle') if b.force.get(x)]
    sc.fixes.append(('shot %d' % (b.i + 1), 'F-WIDE', old + ' (' + '; '.join(why[:2]) + ')',
                     '%s chest-up from %s: the wide would repeat the card picture or its order%s' % (
                         b.angle, b.setup, (' (the wide rule wins over force.%s)' % ', force.'.join(forced)) if forced else '')))
    return True


def pick_setup(sc, b, prev, prev2):
    best = None
    for idx, k in enumerate(sc.setup_keys):
        s = sc.setups[k]
        v = 0.0
        if s.get('card') and b.size in ('wide', 'full'):
            v -= 4
        if b.angle == 'low_under' and s.get('low'):
            v += 2
        elif s.get('low') and b.angle not in ('low_under', 'insert', 'macro', 'through_fg', 'frame_in_frame'):
            v -= 1.5
        if s.get('high') and b.angle not in ('high_down', 'top_down', 'wide_small'):
            v -= 1.5
        if b.angle in ('high_down', 'top_down') and s.get('high'):
            v += 2
        if b.angle in ('through_fg',) and sc.setup_near.get(k):
            v += 1
        # a set-up that knows whose face it sees never takes a face shot of someone it sees from behind
        if not sees_ok(sc, b, k):
            v -= 40
        # the plan: a set-up across the line, with the subject outside its look, or that
        # cannot shoot this angle for these positions is out (the light and card scores below stay)
        if sc.blk and not geo_ok(sc, b, k)[0]:
            v -= 1000   # a hard rule outweighs every preference below
        if k in (b.get('excl_setups') or ()):
            v -= 1000   # the lint's fix loop took this set-up off the shot
        if sc.blk and k in sc.blk.setups:
            # a wide only from a set-up that keeps the card's side and order and stands
            # 30-50 degrees off the card (the first one high); the plan's high wide set-ups serve wides only
            if sc.blk.synth.get(k) == 'wide' and not wide_class(sc, b, k):
                v -= 1000
            elif (not b.force.get('setup') or b.get('_wide_search')) and not wide_fit(sc, b, k)[0]:
                v -= 500
        if sc.blk and k in sc.blk.setups and b.angle not in ('pov', 'opener'):
            # a face event (a look, a face leak, a turn) is shot where its face is seen; a reverse
            # after a look meets its eyeline 20-45 degrees off the sightline
            fb_ = face_back(sc, b, k)
            v -= 300 * len([e for e in fb_ if e[2] != 'bturn']) + 100 * len([e for e in fb_ if e[2] == 'bturn'])
            v += eyeline_score(sc, b, k, prev)
        v += flow_score(sc, b, k, prev)
        if sc.blk and b.angle not in ('pov', 'opener') and not speakers_seen(sc, b, k, seen_need(sc, b)):
            v -= 60     # this set-up sees a speaker of the shot from behind, or not at all
        if sc.blk and b.angle not in ('pov', 'opener') and k in sc.blk.setups:
            for x in req_speakers(sc, b):
                wg = window_gaze(sc, b, x)
                if wg:
                    # a line said to the window is shot from ahead of the face
                    v += 12 if window_ahead(sc, b, k, x, wg) else -12
        if b.angle == 'frame_in_frame':
            v += 3 if s.get('opening') else (-1 if sc.place.get('openings') else 0)
        if b.angle == 'glass':
            v += 3 if s.get('glass') else 0
        if b.angle == 'reflection':
            v += 3 if s.get('mirror') else 0
        face = b.size in ('close', 'tight', 'chest')
        if sc.newlight:
            G = lib()['light_gen']
            rc = lg_rel_class(setup_rel(sc.place, s))
            szc = lg_class(G['geometry']['size_classes'], b.size, 'medium')
            szc = 'medium' if szc == 'insert' else szc
            W = G['setup_pref']['weights']
            row = (W.get(sc.register) or {}).get(szc) or W['default'].get(szc) or W['default']['medium']
            v += row.get(rc, 0)
        else:
            if face and s.get('toward_key'):
                v += 2
            rel = sun_rel(sc, k)
            if rel is not None and b.size in ('close', 'tight', 'chest', 'medium'):
                ar = abs(rel)
                v += 2 if ar <= 35 else (1 if ar <= 110 else -2)
        if getattr(sc, 'mode', 'scene') == 'face' and (s.get('low') or s.get('high')):
            v -= 5
        # E06: every set-up looks into the card's picture; the card's own view serves once
        dev = abs(wrap180(float(s.get('facing', 0))))
        if dev > 100 and not s.get('card_own'):
            v -= 4
        if s.get('card'):
            used_card = sum(1 for x in sc.beats_all[:b.i] if x.get('setup') == k)
            if used_card or (sc.place_key and sc.place_key in sc.film_card_used):
                v -= 6
        if prev and prev.setup == k:
            v -= 1
            if prev2 and prev2.setup == k:
                v -= 3
            if same_face_pair(prev, b):
                v -= 50     # the same set-up on the same face twice: the model cuts to the reverse for the second
        if geometry_on(sc) and not sc.spec.get('_no_geo_fix') and len(plan_setups(sc)) >= 3 and b.angle != 'opener' and \
                not b.force.get('setup'):
            # 2.3.0: at most two shots of a clip from one set-up when the plan has three or more (B-SETUP3)
            if sum(1 for x in sc.beats_all[:b.i] if x.get('setup') == k and x.get('angle') != 'opener') >= 2:
                v -= 35
        if sc.blk and k in sc.blk.setups and b.angle not in ('pov', 'opener') and not sc.spec.get('_no_geo_fix'):
            v -= 12 * third_conflict(sc, b, k)      # 2.3.0: a set-up whose own picture gives the face the other third
        if (b.type in ('talk', 'listen') and prev and prev.angle == 'ots' and b.angle == 'ots'
                and prev.who == b['with'] and prev.setup in sc.setups):
            d = abs(((setup_world(sc, k) - setup_world(sc, prev.setup)) + 540) % 360 - 180)
            if d >= 135:
                v += 3
        if b.last and s.get('card'):
            v -= 3
        if b.i == (1 if sc.beats_all and sc.beats_all[0].get('opener_shot') else 0) and sc.carry and sc.carry.get('last', {}).get('setup') == k:
            v -= 1
        v += tiny(sc.id, sc.seed, b.i, k, b.roll, 'setup')
        if any(x[0] == k and x[1] == b.angle and x[2] == b.move for x in reroll_avoid(b)):
            v -= 100    # the same angle and move (forced) from the same set-up is the old choice
        if best is None or v > best[0]:
            best = (v, k)
    k = best[1]
    if sc.setups[k].get('card') and b.size in ('wide', 'full') and not sc.blk:
        alt = [x for x in sc.setup_keys if not sc.setups[x].get('card') and geo_ok(sc, b, x)[0]]
        alt = [x for x in alt if sees_ok(sc, b, x)] + [x for x in alt if not sees_ok(sc, b, x)]
        if alt and 'F-CARD' not in sc.keep and not b.force.get('setup'):
            sc.fixes.append(('shot %d' % (b.i + 1), 'F-CARD', 'a wide from the card\'s own view (%s)' % k, 'set-up %s' % alt[0]))
            k = alt[0]
    return k


def third_conflict(sc, b, k):
    """2.3.0: 1 when set-up k would put this shot's face on one third (the plan's order, or force.third) and its own
    picture on the other (B-THIRD), else 0."""
    blk = sc.blk
    A = dict(lib()['angles'], **lib()['angles_forced']).get(b.angle) or {}
    who = b.get('fwho') or b.who
    if centre_asked(sc, b) or who not in blk.tags:
        return 0
    try:
        views = lib()['sizes'][b.size]['views']
        lens = BK.hfov_for(b.view if b.view in lib()['views'] else views[0], sc.aspect)
        nat = natural_third(sc, b, who, A, setup=k, lens=lens)
        if not nat:
            return 0
        ft = b.force.get('third')
        near = b.get('fnear') if b.get('fwho') else b['with']
        req = ft if ft in ('left', 'right') else blk.third(k, who, blk.where_t(who, blk_shot(sc, b)), near if near in blk.tags else None)
    except Exception:
        return 0
    return 1 if req and req != nat else 0


FACE_SIZES = ('medium', 'chest', 'close', 'tight')


def same_face_pair(p, b):
    """two consecutive shots on the same person's face (medium or closer, no insert, no POV, no opener, no jump cut
    asked): from one set-up the model plays the second as the reverse, and its line goes to the back of a head."""
    if p is None or b is None or b.cut == 'jump':
        return False
    if p.angle in ('opener', 'pov', 'insert', 'macro') or b.angle in ('opener', 'pov', 'insert', 'macro'):
        return False
    if p.size not in FACE_SIZES or b.size not in FACE_SIZES:
        return False
    fa, fb = p.get('fwho') or p.who, b.get('fwho') or b.who
    return bool(fa and fa == fb)


def same_face_risk(sc, b, a, prev):
    """angle a of shot b would frame the face the shot before framed, and only that shot's set-up can shoot it."""
    if not sc.blk or prev is None or not prev.setup or b.cut == 'jump' or prev.size not in FACE_SIZES:
        return False
    if prev.angle in ('opener', 'pov', 'insert', 'macro'):
        return False
    A = dict(lib()['angles'], **lib()['angles_forced']).get(a) or {}
    if A.get('class') in ('insert', 'pov', 'wide', 'high'):
        return False
    if frame_pair(sc, b, a)[0] != (prev.get('fwho') or prev.who):
        return False
    ks = [b.force['setup']] if b.force.get('setup') in sc.setups else \
        [k for k in sc.setup_keys if k not in (b.get('excl_setups') or ())]
    can = {k for k in ks if geo_ok(sc, b, k, a)[0] and sees_ok(sc, b, k)}
    return bool(can) and can <= {prev.setup}


_DET = r"(?:the|a|an|her|his|their|its|one|two|both|it|them)\b"
STATE_EN = re.compile(r"\b(?:unwraps?|wraps? up|shuts?|closes?|opens?|unfolds?|folds?|tears?|rips?|breaks?|snaps?|crumples?|crushes|"
                      r"drops?|hands?(?: over)?|passes|tosses|throws?|pockets?|spills?|empties|seals?|locks?|unlocks?|"
                      r"slides?|pushes|tucks?|stuffs?|takes?)(?:\s+\w+ly)?\s+(?P<obj>" + _DET + r"[^,;.]{0,40})|"
                      r"\b(?:takes?|pulls?|peels?|strips?)\s+(?P<obj2>" + _DET + r"[^,;.]{0,40}?)\s+(?:off|out)\b|"
                      r"\b(?:sets?|puts?|lays?|places?|drops?)\s+(?P<obj3>" + _DET + r"[^,;.]{0,40}?)\s+(?:down|on|onto|in|into)\b", re.I)
STATE_ZH = re.compile(r'把(?P<obj>[^，。；、]{1,16}?)(?:递给|交给|扔|丢|放下|放在|放进|塞进|摘下|脱下|撕|折起|折好|叠好|揉成|倒出|点燃|吹灭|'
                      r'拆开|解开|打开|合上|关上|扣上)|(?:接过|脱下|摘下|拆开|解开|合上|关上|拿走|抽出|扔下|丢下)了?(?P<obj2>[^，。；、]{1,12})')
OBJ_END_EN = re.compile(r"\s+(?:under|on|onto|in|into|to|toward|towards|from|over|across|beside|between|behind|with|off|out|down|up|"
                        r"and|at|against|through|round|around|slowly|flat|deep|back)\b.*$", re.I)


def prop_state_check(sc, beats):
    """CHECK F-STATE: a `by` or `turn.by` that changes a prop (unwraps, shuts, hands over, drops, takes off, sets down)
    with no `props.<thing>.states` row near its second and no beat-level holder change: the change is not drawn and
    the lock keeps the old state."""
    names = thing_names(sc)
    done = set()
    for b in beats:
        if b.part or b.get('opener_shot') or b.src in done:
            continue
        done.add(b.src)
        tn = b.get('turn') if isinstance(b.get('turn'), dict) else {}
        for fld, v, t0 in (('by', b.get('by'), None), ('turn.by', tn.get('by'), tn.get('t'))):
            if not v:
                continue
            en = canon(v)
            zh = T(v, 'zh') if isinstance(v, dict) else (en if RX['han'].search(en) else '')
            for txt, rx in ((en, STATE_EN), (zh, STATE_ZH)):
                if not txt or (rx is STATE_EN and RX['han'].search(txt)) or not rx.search(txt):
                    continue
                for cl in re.split(r'[;；]|,\s*(?:and\s+)?(?=(?:then\s+)?[a-z]+s\b)', txt):
                    key = None
                    for m in rx.finditer(cl):
                        # the prop is the act's own object ("sets her bottle down", "pulls the loose wrap off"), never a
                        # thing elsewhere in the clause ("lays two slices in the lunchbox")
                        obj = m.groupdict().get('obj') or m.groupdict().get('obj2') or m.groupdict().get('obj3') or ''
                        if rx is STATE_EN:
                            obj = OBJ_END_EN.sub('', obj)       # the noun phrase only ("his hand", not "his hand under the blanket")
                            if re.match(r'(?:it|them)\b', obj, re.I):
                                continue        # a pronoun object is not read (it may be a hand or a garment)
                        keys = [k for k, nm in names.items() if names_in(obj or '', nm) or
                                names_in(obj or '', [re.sub(r'(?<=[a-z])s$', '', x) for x in nm])]
                        key = b.thing_key if b.thing_key in keys else (keys[0] if keys else None)    # the beat's own thing first
                        if key:
                            break
                    if not key:
                        continue
                    t = t0 if isinstance(t0, (int, float)) and not isinstance(t0, bool) else (AC.act_time(cl) or AC.act_time(txt))
                    if t is None:
                        continue
                    pv = sc.props.get(key) if isinstance(sc.props.get(key), dict) else {}
                    rows = [r for r in (pv.get('states') or []) if isinstance(r, list) and len(r) >= 3]
                    if any(isinstance(r[1], (int, float)) and abs(float(r[1]) - float(t)) <= 1.5 for r in rows):
                        continue
                    if isinstance(b.get('props'), dict) and key in b['props']:
                        continue        # a beat-level holder change carries it
                    where = 'beats[%d].%s' % (b.src if isinstance(b.src, int) else b.i, fld)
                    nm = T((sc.things.get(key) or {}).get('name') or key, 'en')
                    sc.checks.append((where, 'F-STATE', 'at %s s the act changes %s ("%s"), but props.%s.states has no row from about %s s: '
                                      'add one ["the new state", %s, <end>, "where it is"] so the change is drawn and held'
                                      % (fmt_t(t), nm, cl.strip()[:70], key, fmt_t(t), fmt_t(t))))
                    break
                break


FRAMING_FG = re.compile(r"\b(?:window|porthole|doorway|door ?frame|arch(?:way)?|hatch|mirror|frame)\b|窗|舷窗|门框|门洞|拱|镜子|框", re.I)
LIGHT_WORDS = {'fluorescent': r"fluorescent|tube light|日光灯|灯管", 'candle': r"candle|蜡烛", 'neon': r"\bneon\b|霓虹",
               'streetlight': r"street ?light|street lamp|路灯", 'screen': r"\bscreen\b|monitor|屏幕|显示器",
               'bare_bulb': r"bulb|灯泡", 'fire': r"\bfire\b|bonfire|篝火|炉火", 'window': r"\bwindow\b|窗"}


def no_guess_checks(sc):
    """CineDance 1.2, the no-guessing rule: what the engine would otherwise fill with a default is asked or flagged.
    C-STYLE (QUESTION) the scene sets no camera_style; L-TYPE the key light's type gives a colour its own words
    contradict; C-FRAME a set-up's near foreground is a thing that frames the view (the model shoots through it)."""
    if getattr(sc, 'mode', 'scene') != 'scene':
        return
    sp = sc.spec if isinstance(sc.spec, dict) else {}
    if not sp.get('camera_style'):
        sc.asks.append(('camera_style is not set for this scene: "live_handheld" (every shot handheld), "poetic_handheld" '
                        '(handheld, drifting to light and detail) or "plan" (inserts, points of view and wides held still)?',
                        'built with live_handheld until answered'))
    key = ((sc.place or {}).get('light') or {}).get('key') if isinstance((sc.place or {}).get('light'), dict) else None
    if isinstance(key, dict) and key.get('type') and not key.get('colour'):
        words = ' '.join(T(key.get(f), lg) for f in ('what', 'lands') for lg in ('en', 'zh') if key.get(f))
        for typ, rx in LIGHT_WORDS.items():
            if typ != key['type'] and re.search(rx, words, re.I):
                sc.checks.append(('place.light.key', 'L-TYPE', 'the key light is type "%s" but its words name a %s; the '
                                  'prompt would print the %s colour. Advice: set type "%s" or give key.colour' % (
                                      key['type'], typ, key['type'], typ)))
                break
    for k, su in ((sc.place or {}).get('setups') or {}).items():
        for n in (su.get('near') or []) if isinstance(su, dict) else []:
            txt = ' '.join(T(n, lg) for lg in ('en', 'zh')) if isinstance(n, dict) else str(n)
            if FRAMING_FG.search(txt):
                lab = T(n, 'en') if isinstance(n, dict) else str(n)
                sc.checks.append(('place.setups.%s' % k, 'C-FRAME', 'the near foreground "%s" frames the view: a push past '
                                  'it renders as a shot through it. Advice: a near thing with no opening (a bottle, a '
                                  'basket, a chair back)' % lab))
                break


def layout_checks(sc, beats):
    """2.4.0 (C), CHECK only: B-DENSE a shot with 3 or more events (do, acting items, line starts); B-ACTLONG an action
    shot over 3 s; B-CUTS fewer story cuts than one per 3 s; B-SIZE30 under 30 % of story shots close or tight (2.4.3; chest no longer counts);
    B-PEAKSIZE a peak shot wider than close; B-SAMESETUP one set-up in two shots in a row."""
    if getattr(sc, 'mode', 'scene') != 'scene' or layout_plan(sc.spec):
        return
    for b in beats:
        if b.get('_shift'):
            sc.tips.append('F-SHIFT: shot %d: %s so a cut fits at %s s' % (
                b.i + 1, ', '.join('%s s → %s s' % (fmt_t(a), fmt_t(z)) for a, z in b['_shift']), fmt_t(b['_shift_cut'])))
    story = [b for b in beats if not b.get('opener_shot')]
    if not story:
        return
    for b in story:
        evs = sorted(set([round(float(x), 2) for x in list(b.evs or []) + list(b.acts or [])]))
        n = len(evs) + len(b.lines or [])
        where = 'shot %d' % (b.i + 1)
        if n >= 3:
            sc.checks.append((where, 'B-DENSE', '%d events in one shot (%s s%s): no cut fits between them (an event 0.6 s '
                              'after a cut, the key event and a line 1.0 s; 0.4 s before it, a key event 0.8 s, an impact '
                              '0.3 s). Advice: %s.' % (
                                  n, ', '.join(fmt_t(x) for x in evs), ' + %d line(s)' % len(b.lines) if b.lines else '',
                                  layout_gap_advice(sc, b, evs))))
        if engine_cuts(sc.spec) and layout_action(sc, b) and float(b.te) - float(b.ts) > 3.0 + 1e-6:
            sc.checks.append((where, 'B-ACTLONG', 'an action shot of %s s (%s–%s s), over 3 s. Advice: %s; an action part '
                              'lasts 1.5 s or more.' % (fmt_t(float(b.te) - float(b.ts)), fmt_t(b.ts), fmt_t(b.te),
                                                        layout_gap_advice(sc, b, evs))))
    if not engine_cuts(sc.spec):
        for a, b in zip(story, story[1:]):
            if a.setup and a.setup == b.setup:
                sc.checks.append(('shot %d|%d' % (a.i + 1, b.i + 1), 'B-SAMESETUP', 'set-up %s in two shots in a row. Advice: '
                                  'another set-up for the second shot.' % a.setup))
        return
    cuts = len(story) - 1
    need = int(math.ceil(float(sc.dur) / 3.0 - 1e-6))
    if cuts < need:
        sc.checks.append(('scene', 'B-CUTS', '%d story cuts in %s s, the norm is %d (one per 3 s; the opener\'s cut does not '
                          'count). Advice: more beats of 2–3 s with one or two events each, or about 1 s between two events '
                          '(1.4 s around a key event or a line) so the engine can cut between them; see B-DENSE.' % (cuts, fmt_t(sc.dur), need)))
    # 2.4.3: only close and tight count (on renders 中近景 / chest drew a face as small as 中景 / medium: 0.22 vs 0.20 of
    # the frame height; 近景 / close 0.42)
    close = [b for b in story if b.size in ('close', 'tight')]
    if len(close) * 10 < 3 * len(story):
        forced = [b.i + 1 for b in story if (b.force or {}).get('size')]
        sc.checks.append(('scene', 'B-SIZE30', '%d of %d story shots are close or tight, under 30 %%%s. Advice: give the face '
                          'beats force.size close (a chest shot renders about as wide as a medium one).' % (
                              len(close), len(story), ('; forced sizes on shots %s' % ', '.join(map(str, forced))) if forced else '')))
    for b in story:
        if b.get('peak') and b.size not in ('close', 'tight'):
            sc.checks.append(('shot %d' % (b.i + 1), 'B-PEAKSIZE', 'the peak shot is %s%s. Advice: the peak plays close or tight '
                              '(force.size close).' % (b.size, ' (forced)' if (b.force or {}).get('size') else '')))
    for a, b in zip(story, story[1:]):
        if a.setup and a.setup == b.setup:
            sc.checks.append(('shot %d|%d' % (a.i + 1, b.i + 1), 'B-SAMESETUP', 'set-up %s in two shots in a row%s. Advice: '
                              'another set-up for the second shot.' % (
                                  a.setup, ' (forced)' if ((a.force or {}).get('setup') or (b.force or {}).get('setup')) else '')))


def repeat_check(sc, beats):
    """B-REPEAT: two consecutive shots from one set-up on the same face (the solver avoids it; a forced set-up or a
    plan with one view of that face keeps it)."""
    rows = [b for b in beats if b.angle]
    for p, b in zip(rows, rows[1:]):
        if p.setup and p.setup == b.setup and same_face_pair(p, b):
            sc.checks.append(('shot %d' % (b.i + 1), 'B-REPEAT', 'shots %d and %d are both from set-up %s on the face of %s: the '
                              'model cuts to the reverse for the second, so its acts and lines go to the back of a head. '
                              'Give one of them another set-up (force.setup) or merge the two beats' % (p.i + 1, b.i + 1, b.setup, b.get('fwho') or b.who)))


def flow_score(sc, b, k, prev):
    """a set-up keeps a move's screen direction across the cut (-25 when it turns a move round
    against the shot before, -8 against the direction most set-ups give a move that runs on past this shot), and the shot
    that holds an emergence (a person coming in through an exit or stepping out from a hiding spot) sees where it comes
    from (-30 when the source is not in its widest view for this size)."""
    blk = sc.blk
    if not blk or k not in blk.setups or b.angle in ('pov', 'opener'):
        return 0.0
    ANG = dict(lib()['angles'], **lib()['angles_forced'])
    if ANG.get(b.angle, {}).get('class') in ('pov', 'insert'):
        return 0.0
    v = 0.0
    pv = (prev.setup, prev.ts, prev.te) if prev is not None and prev.setup in blk.setups and prev.angle != 'opener' else (None, None, None)
    for tag, why, d1, d2 in blk.reversals(k, b.ts, b.te, *pv):
        v -= 200 if why == 'prev' else 60     # one screen direction per move, by construction
    ems = blk.emergences(b.ts, b.te)
    if ems:
        views = lib()['sizes'].get(b.size, {}).get('views') or ['63']
        hf = max(BK.hfov_for(x, sc.aspect) for x in views)
        for tag, em in ems:
            if not blk.shows_source(k, em, hf):
                v -= 120     # outweighs the face and eyeline scores (an emergence is seen coming from its place)
    if blk.main:
        # a set-up that shows the LINE's main pair the other way round (a shot about another pair
        # may stand across the main line) is the last choice among the set-ups the plan allows
        hf = BK.hfov_for((lib()['sizes'].get(b.size, {}).get('views') or ['63'])[0], sc.aspect)
        if blk.line_inverted(k, blk_shot(sc, b), hf):
            v -= 30
    return v


def view_mode(v):
    return lib()['views'][v]['mode']


def pick_view(sc, b, prev):
    L = lib()
    A = dict(L['angles'], **L['angles_forced'])[b.angle]
    if A.get('view'):
        return A['view']
    if sc.glass == 'anamorphic' and b.size in ('chest', 'close', 'tight'):
        return 'ana40'
    lst = list(L['sizes'][b.size]['views'])
    if b.size in ('close', 'tight'):
        g = L['genres'].get(sc.genre, {})
        lst = [v for v in g.get('close_views', []) if v in L['views'] and v != 'ana40'] + [v for v in lst]
        lst = list(dict.fromkeys(lst))
    best = None
    for idx, v in enumerate(lst):
        s = -idx * 0.8
        if prev and prev.view == v:
            s -= 2
        if b.size in ('close', 'tight') and sc.last_close_mode and view_mode(v) == sc.last_close_mode:
            s -= 2
        if sc.blk and b.setup in sc.blk.setups and b.angle not in ('pov',) and \
                not sc.blk.eligible(blk_shot(sc, b), b.setup, BK.hfov_for(v, sc.aspect))[0]:
            s -= 20     # the subject must stay inside this lens's look from the set-up (B-ANGLE)
        if b.angle == 'low_under' and v in ('29', '18', '10'):
            s -= 50     # no low angle with a long lens
        if v in BK.lib()['v403']['wide']['long_views'] and wide_class(sc, b):
            s -= 50     # never a far long-lens wide (p403 widetest V4: the far view fell back to the card)
        if sc.blk and b.angle == 'reflection' and b.setup in sc.blk.setups:
            mk = mirror_mark(sc, b.setup)
            if mk and sc.blk._mark_visible(mk, b.setup, BK.hfov_for(v, sc.aspect)) != 'ok':
                s -= 40     # the mirror of a reflection stays inside this lens's field (B-VIEW)
        if sc.blk and b.setup in sc.blk.setups and b.angle not in ('pov', 'opener'):
            # a speaker of the shot stays inside the frame this lens gives
            fw_ = b.get('fwho') or b.who
            oth = [x for x in seen_need(sc, b) if x != fw_ and x in sc.blk.tags]
            if oth and fw_ in sc.blk.tags:
                hfv = BK.hfov_for(v, sc.aspect)
                if any(sc.blk.out_of_frame(b.setup, fw_, [x], speaker_t(sc, b, x), hfv, b.get('fnear') or b['with']) for x in oth):
                    s -= 30
            # the partner an over-the-shoulder, a two in depth or a two-shot names stays inside the
            # frame this lens gives (WHERE would put them out of frame)
            if A.get('class') in ('shoulder', 'depth', 'two'):
                bd_ = blk_shot(sc, b)
                if bd_['who'] in sc.blk.tags and bd_['partner'] in sc.blk.tags and \
                        not sc.blk._partner_in_frame(bd_, b.setup, bd_['who'], bd_['partner'], BK.hfov_for(v, sc.aspect)):
                    s -= 30
            # the lens of an emergence shot keeps its source in view
            for tag, em in sc.blk.emergences(b.ts, b.te):
                if sc.blk.shows_source(b.setup, em, BK.hfov_for(v, sc.aspect)):
                    s += 4
        s += tiny(sc.id, sc.seed, b.i, v, 'view', b.roll)
        if best is None or s > best[0]:
            best = (s, v)
    v = best[1]
    if b.size in ('close', 'tight'):
        sc.last_close_mode = view_mode(v)
    return v


def pick_height(sc, b, prev, prev2):
    L = lib()
    a = b.angle
    if a == 'low_under':
        return 'knee' if b.size in ('close', 'chest', 'tight') else 'hip'
    if a in ('high_down', 'top_down'):
        return 'above'
    if a == 'pov':
        return 'eye'
    su = sc.setups.get(b.setup, {})
    if su.get('low'):
        return 'knee' if b.size in ('close', 'chest', 'tight', 'insert') else 'hip'
    if su.get('high'):
        return 'above'
    if is_action(sc, b):
        opts = list(L['camera']['action_heights'])
    else:
        opts = ['chest', 'eye', 'shoulder', 'hip']
        ch = sc.P(b.who).get('camera_height')
        if ch in opts:
            opts.remove(ch)
            opts.insert(0, ch)
        if b.type == 'confront' and 'hip' in opts:
            opts.remove('hip')
            opts.insert(0, 'hip')
    for o in opts:
        if prev and prev2 and prev.height == o and prev2.height == o:
            continue
        if prev and prev.height == o and len(opts) > 1 and tiny(sc.id, b.i, o) < 0.3:
            continue
        return o
    return opts[0]


THIRD_GEO_CLASSES = ('face', 'profile', 'back', 'low', 'through')


def natural_third(sc, b, who, A, setup=None, lens=None):
    """2.3.0: the third the set-up's own picture (its position, its facing, the shot's lens) gives the shot's face:
    'left' / 'right' when the face falls in an outer third of it, None when either third works (its middle third, no
    plan, an insert, a POV, a wide, the opener)."""
    blk = sc.blk
    k = setup or b.setup
    if not blk or k not in blk.setups or who not in blk.tags or b.angle == 'opener' or not geometry_on(sc):
        return None
    if A.get('class') not in THIRD_GEO_CLASSES or b.size in ('insert', 'wide') or 'B-THIRD' in sc.keep:
        return None     # a two-shot, an over-the-shoulder, a walk beside: the pair's order sets the third
    bd = blk_shot(sc, b)
    return blk.natural_third(k, who, blk.where_t(who, bd), lens or shot_hfov(sc, b))


def place(sc, b):
    """Third, mass, near shoulder and the counterweight of the shot (the one rule). 4.0: the third and the
    screen order come from the plan, the counterweight from a thing of
    the place in this set-up's own view, and in a two-shot, a
    depth or a side shot never from a person in the frame."""
    L = lib()
    lang = sc.lang
    ANG = dict(L['angles'])
    ANG.update(L['angles_forced'])
    A = ANG[b.angle]
    who, near = b.get('fwho') or b.who, b.get('fnear') if b.get('fwho') else b['with']
    blk = sc.blk
    side = None
    b.order = []
    if blk and b.setup in blk.setups and A['class'] != 'pov':
        bd = blk_shot(sc, b)
        tm = (b.ts + b.te) / 2.0
        pres = [p for p in blk.present(b.ts, max(b.te, b.ts + 0.01)) if p not in blk.groups]
        b.order = blk.order(b.setup, pres, tm)
        if b.angle == 'opener' and sc.opener:
            b.order = [p for p in sc.opener.get('who') or [] if p not in blk.groups]     # with who comes in
        if who in blk.tags:
            # the second WHERE reads (a mover where the move leaves them), so the placement and WHERE agree
            # the opener's WHERE places everyone in screen order (Blocking.screen_thirds), and so does its third
            side = (blk.screen_thirds(b.setup, pres, bd).get(who) if b.angle == 'opener' else None) or \
                blk.third(b.setup, who, blk.where_t(who, bd), near if (near in blk.tags and b.angle != 'opener') else None)
    if side is None:
        side = subject_side(sc, b)
    if side is None:
        # one person, no plan: the side follows the set-up, stable per set-up
        idx = sc.setup_keys.index(b.setup) if b.setup in sc.setup_keys else 0
        side = 'left' if idx % 2 == 0 else 'right'
        if 'walk' in b.needs and getattr(sc, 'walk_side_fixed', None):
            side = sc.walk_side_fixed
        if 'walk' in b.needs:
            sc.walk_side_fixed = side
    ft = b.force.get('third')
    b.centre = centre_asked(sc, b)      # centred only where the user asked (force.third "centre"), with a NOTE
    nat = natural_third(sc, b, who, A) if not b.centre else None
    if ft in ('left', 'right'):
        if nat and nat != ft:
            sc.checks.append(('shot %d' % (b.i + 1), 'B-THIRD', 'force.third %s, but set-up %s puts %s on the %s of its own '
                              'picture: the model is asked to swing the frame across the face and tends to centre it; '
                              'force a set-up that sees %s on the %s side, or let the script take the %s third'
                              % (ft, b.setup, who, nat, who, ft, nat)))
        side = ft
    elif nat and side and nat != side:
        # 2.3.0: the third the set-up's own picture gives the face (B-THIRD), never one written against it
        sc.fixes.append(('shot %d' % (b.i + 1), 'B-THIRD', 'the %s third (set-up %s puts %s on the %s)' % (side, b.setup, who, nat),
                         'the %s third' % nat))
        side = nat
    elif ft and not b.centre:
        if True:  # F-CENTRE cannot be switched off
            sc.fixes.append(('shot %d' % (b.i + 1), 'F-CENTRE', 'third: %s' % ft, 'the %s third' % side))
    if b.centre:
        sc.fixes.append(('shot %d' % (b.i + 1), 'CENTRED', 'force.third: centre', centre_words('note', 'en')))
    if A['class'] == 'pov':
        pt = b.get('pov') or pov_target(sc, b)
        b.pov = pt
        side = opp(side) if (pt and pt[0] == 'person') else side
    b.third = side
    b.other = opp(side)
    b.mass = b.other
    # the near person of an over-the-shoulder has their back to the frame, so the shoulder at the
    # edge the mass sits on is their own shoulder of that side (8233078 named the other one in 6 of 6 OTS rows)
    b.nside = b.mass
    # the counterweight, first match
    su = sc.setups.get(b.setup, {})
    # the near foreground is a thing of the action's own spot (Scene._foreground)
    nears = [sc.T(x) for x in sc.setup_near.get(b.setup, [])]
    fgobj = nears[(b.i // max(1, len(sc.setup_keys))) % len(nears)] if nears else ''
    b.fg = fgobj
    held = b.force.get('held_by')
    two_kind = A['class'] in ('two', 'depth', 'side')      # B36: both people are the subject, nobody is the mass
    partner_in = bool(near) and not two_kind and (A['class'] in ('shoulder',) or
                                                  (b.size in ('medium', 'full', 'wide') and b.type in ('talk', 'walk_talk', 'confront', 'intimate', 'exit', 'hit', 'comic', 'listen')))
    hk = A.get('held')
    nl = sc.label(near) if near else ''
    bh_name, miv = geo_marks(sc, b)
    b.held_kind = 'thing'
    # a person holds the other side only when the one presence source puts them in this frame
    # (WHERE says the same); a person the plan does not place keeps the 3.5.6 rule
    near_seen = in_frame(sc, b, near, A) if near else False
    near_seen = True if near_seen is None else near_seen
    if near_seen and near and A['class'] not in ('shoulder', 'two', 'depth', 'side') and geo_in(sc, b, near) is False:
        near_seen = False       # 2.3.0: the shot's own frame (its size at the face's distance) leaves them out
    if near_seen and near and screen_side(sc, b, near) not in (None, b.other):
        near_seen = False       # in the frame, but on the subject's own side: it cannot hold the other side
    if held:
        if lang == 'zh' and not RX['han'].search(sc.T(held) or ''):
            sc.zh_missing.append(('beats[%d].force.held_by' % b.src, sc.T(held)))     # 2.2.0: never English in a zh frame
        held = sc.T(held)
        b.held_kind = 'thing'
    elif hk == 'near_shoulder' and near and near_seen:
        held = fill(T(L['words']['soft_shoulder'], lang), near=nl)
        b.held_kind = 'person'
    elif hk == 'near_close' and near and not two_kind and near_seen:
        held = fill(T(L['words']['close_soft'], lang), near=nl)
        b.held_kind = 'person'
    elif hk == 'fg' and fgobj:
        held, b.held_kind = fgobj, 'fg'
    elif hk == 'wall':
        held, b.held_kind = T(L['words']['wall'], lang), 'place'
    elif hk == 'own_shoulder':
        held = fill(T(L['words']['own_shoulder'], lang), who=sc.label(who))
        b.held_kind = 'person'
    elif partner_in and near_seen and A['class'] not in ('pov',):
        # a partner who speaks in this shot is sharp on the other third (as WHERE writes them)
        sharp_ = near in req_speakers(sc, b) and A['class'] not in ('insert', 'depth', 'shoulder')
        held = fill(T(lib()['p402']['sharp_other'] if sharp_ else L['words']['soft_at_edge'], lang), near=nl, other=side_word(b.other, lang))
        b.held_kind = 'person'
    elif fgobj:
        held, b.held_kind = fgobj, 'fg'
    elif b.thing:
        held, b.held_kind = b.thing, 'thing'
    else:
        held = geo_counterweight(sc, b, bh_name, miv)
        b.held_kind = 'landmark' if held else 'place'
        if not held:
            held = fill(T(L['words']['open_depth'], lang), place=sc.T(sc.place.get('name')) or sc.T(sc.place.get('card')) or 'the place')
    b.held_by = held
    if b.centre and b.held_kind == 'fg' and A.get('form', 'pin') != 'two':
        b.held_by, b.held_kind = None, 'none'       # a frame centred on request has no near mass on one side
    if A['class'] == 'pov':
        pt = b.pov
        if pt and pt[0] == 'thing':
            b.target = pt[1]
            b.target_person = False
        elif pt:
            b.target = sc.label(pt[1])
            b.target_person = True
        else:
            b.target = sc.label(near) if near else b.thing
            b.target_person = bool(near)
    # who looks where
    if b.thing and b.type in ('reveal', 'detail', 'alone', 'establish'):
        b.toward = b.thing
    else:
        b.toward = sc.label(near) if near else (b.thing or fill(T(L['words']['edge_toward'], lang), other=side_word(b.other, lang)))
    # the gaze the beat's own words name wins over the partner ("says it to the dark street window, his
    # back to @ines": the face turns toward the window, never toward @ines)
    g = getattr(b, 'gz', None) or {}
    gl = g.get(lang)
    back = gaze_back(b)
    if gl and gl[0] == 'person' and gl[1] in sc.people and gl[1] != b.who:
        b.toward = sc.label(gl[1])
    elif gl and gl[0] == 'text':
        b.toward = gl[1]
    elif back and (b.toward == sc.label(back) or (gl and gl[0] == 'phone')):
        b.toward = fill(T(L['words']['edge_toward'], lang), other=side_word(b.other, lang))
    if sc.blk and who in req_speakers(sc, b) and not (gl and gl[0] in ('person', 'text')):
        wg = window_gaze(sc, b, who)
        if wg:
            b.toward = sc.blk._name(wg[0])     # the line goes to the window, not to the partner


def geo_counterweight(sc, b, bh_name, miv):
    """The thing of the place that holds the other side of a single's frame: with a plan, a mark this set-up really sees
    toward that side, else the mark behind the face, else the first mark in view; with no plan, the set-up's own words
    of what stands behind a face seen from it. '' when there is none (the open depth of the place then)."""
    if miv:
        side_marks = [nm for nm, sd, k in miv if sd == b.other]
        if side_marks:
            return side_marks[0] if b.other == 'left' else side_marks[-1]
        if bh_name:
            return bh_name
        return miv[0][0]
    su = sc.setups.get(b.setup, {})
    if su.get('behind'):
        return sc.T(su['behind'])
    return ''


# ---------------------------------------------------------------- rendering

def setup_text(sc, k):
    s = sc.setups.get(k, {})
    txt = sc.T(s if isinstance(s, dict) and ('en' in s or 'zh' in s) else s.get('text', k))
    # the templates say "from {setup}": a set-up written as "from the door …" would read "from from"
    return re.sub(r'^\s*from\s+', '', txt, flags=re.I) if isinstance(txt, str) else txt


def event_bits(sc, b):
    """{at}, {atw}, {cause} for the move templates."""
    L = lib()
    lang = sc.lang
    do = sc.T(b.get('do'))
    t = b.event_t
    cause = ''
    if t is not None:
        rx = RX['time_' + ('zh' if RX['han'].search(do) else 'en')]
        # an event carried in from the shot before (carry_events) is not this shot's own cue
        m = next((x for x in rx.finditer(do) if float(x.group(1)) not in (b.get('_carried') or [])), None)
        if m:
            rest = do[m.end():]
            rest = re.split(r'[,;.:，；。：]', rest.lstrip(' ,，时的'), 1)[0].strip()
            cause = cause_clause(sc, b, rest)
            # the camera reacts only to an event of someone this frame holds
            if cause and any(in_frame(sc, b, p_) is False for p_ in named_people(sc, cause, [x for x in sc.people if x != b.who])
                             + [m_.group(0) for m_ in RX['tag'].finditer(cause) if m_.group(0) in sc.people]):
                cause = ''
    if not cause:
        if onscreen_speakers(b):
            sp = onscreen_speakers(b)[0]
            cause = fill(T(L['words']['speaks'], lang), who=sc.label(sp))
            if t is None and b.windows:
                t = b.windows[0][0]
        elif b.thing and b.get('free_insert'):
            cause = fill(T(L['v351']['insert']['free_cause'], lang), thing=b.thing)
        elif b.thing:
            cause = fill(T(L['words']['reaches'], lang), who=sc.label(b.who), thing=b.thing)
        elif b.who is None:
            cause = T(lib()['v40_auto']['nobody']['cause'], lang)      # nobody shifts weight in an empty place
        else:
            cause = fill(T(L['camera']['body_cause'], lang), who=sc.label(b.who))
    if t is not None:
        at = ('at %ss, ' % fmt_t(t)) if lang == 'en' else ('%s秒，' % fmt_t(t))      # one time marker
        atw = (' at %ss' % fmt_t(t)) if lang == 'en' else ''
        atz = ('%s秒，' % fmt_t(t)) if lang == 'zh' else ''
    else:
        at, atw, atz = '', '', ''
    return dict(at=at, atw=atw, atz=atz, cause=cause), t


_CONJ_EN = re.compile(r'^(?:and|then|but|so|as|while|when|or|just|once)(?:\s+|$)', re.I)
_PREP_EN = re.compile(r'^(?:from|with|into|onto|in|on|at|by|for|of|over|under|toward|towards|across|through|behind|beside|near|to|after|before'
                      r'|until|during|without|against|along|around|past|up|down|off|out)\b', re.I)
_SUBJ_EN = re.compile(r'^(?:@\w+|he|she|they|it|i|we|you|someone|everyone|the|a|an|his|her|their|its|this|that|these|those|both|each|every|one)\b',
                      re.I)
_CUT_EN = re.compile(r'\s+(?:to|where|while|which|that|as|and|then|so|until|before|after|because|when|with)\s+')
_TAIL_EN = re.compile(r'(?:\s+(?:the|a|an|of|to|and|in|on|at|with|his|her|their|its|by|for|from|into|as|that|which))+$', re.I)


ZH_VERB_HEAD = re.compile(r'^(?:把|将|隔着|拿|递|伸|转|抬|放|推|拉|走|坐|站|看|望|盯|瞥|低头|举|扶|摸|握|抓|翻|打|拍|敲|点|关|开|掏|摘|戴|脱|擦|'
                          r'喝|吃|笑|哭|说|问|喊|叫|停|跑|跳|蹲|跪|靠|扔|接|撕|写|指|摇|挥|眨|咬|吸|叹|收|合|拆|捡|按|捏|攥|拽|扯|搭|贴|'
                          r'慢慢|轻轻|猛地|突然|一把|一边|又|再|终于|这才)')


def cause_clause(sc, b, rest):
    """the part of `do` after its second, quoted as one whole clause with its subject: never cut inside a word
    ("the faint pencilled h,"), never a bare verb, preposition or conjunction ("as and laughs", "as from her right hand").
    Returns '' when no clause is left (the caller then uses the body cause)."""
    if not rest:
        return ''
    if RX['han'].search(rest):
        if len(rest) > 60:
            return ''
        if b.who and ZH_VERB_HEAD.match(rest):
            rest = sc.label(b.who) + rest       # a clause that opens on its verb takes the beat's subject
        return rest
    c = rest
    while _CONJ_EN.match(c):
        c = _CONJ_EN.sub('', c, 1)
    if not c or _PREP_EN.match(c):
        return ''
    if len(c) > 90:
        cuts = [m.start() for m in _CUT_EN.finditer(c) if 25 <= m.start() <= 90]
        c = c[:cuts[-1]] if cuts else c[:c.rfind(' ', 0, 91)]
        c = _TAIL_EN.sub('', c).rstrip(' ,;')
    if not (_SUBJ_EN.match(c) or c[0].isupper()):
        if not b.who:
            return ''
        c = '%s %s' % (sc.label(b.who), c)      # a clause that opens on its verb takes the beat's subject
    return c if len(c.split()) >= 2 else ''


def contact_t(b):
    con = b.get('contact') if isinstance(b.get('contact'), dict) else {}
    t = con.get('t', b.event_t if b.event_t is not None else b.ts + 1)
    try:
        t = float(t)
    except (TypeError, ValueError):
        t = b.ts + 1
    if not (b.ts <= t < b.te):
        t = b.event_t if (b.event_t is not None and b.ts <= b.event_t < b.te) else min(b.te - 0.5, b.ts + 1)
    return t


def contact_on(b):
    """the one the blow lands on: the contact's `on`, else the person the blow verb of `do` names (2.0.2), else `with`."""
    con = b.get('contact') if isinstance(b.get('contact'), dict) else {}
    return con.get('on') or getattr(b, 'blow_on', None) or b['with']


def holder(sc, key, i, at_end=True):
    """Who holds a prop at the end (or the start) of beat i: the spec's holder, changed by beats."""
    pv = sc.props.get(key)
    h = pv.get('holder') if isinstance(pv, dict) else None
    if getattr(sc, 'mode', 'scene') == 'face':
        return h   # inside the one shot of a face, a prop never leaves the hand that holds it
    last = i if at_end else i - 1
    for b in sc.beats_all[:last + 1]:
        ch = (b.get('props') or {}).get(key)
        if isinstance(ch, dict) and 'holder' in ch:
            h = ch['holder']
    # a state row that puts the prop in someone's hand at that second names the holder (LOCKS,
    # Ends, inserts, end_state and the next part all read it); otherwise the beats' holder
    bs = sc.beats_all or []
    if 0 <= i < len(bs) and bs[i].ts is not None and bs[i].te is not None:
        t = (float(bs[i].te) - 0.01) if at_end else float(bs[i].ts)
        rh = row_holder(sc, key, t)
        if rh:
            return rh
    return h


def state_row(sc, key, t):
    """The state row of a prop that covers second t (the last row also holds a little past its end), or None."""
    pv = sc.props.get(key)
    rows = [r for r in ((pv.get('states') if isinstance(pv, dict) else None) or [])
            if isinstance(r, (list, tuple)) and len(r) > 3 and isinstance(r[1], (int, float)) and isinstance(r[2], (int, float))]
    for r in rows:
        if r[1] <= t < r[2] or (r is rows[-1] and t >= r[2] - 1e-6 and t <= r[2] + 1):
            return r
    return None


ROW_TO_EN = re.compile(r'\b(?:to|toward|towards|at|for|across|over)\s*$', re.I)
ROW_TO_ZH = re.compile(r'(?:递向|递给|伸向|朝|向|对|给|贴着)\s*$')


def hand_row(en, zh):
    """a state row puts its prop in a hand when its first clause says so ("in @sam 's hand, held out to @ruth");
    a row that opens on a place ("on the floor between @grace and @daniel, @stefan's hand on the mop handle") is a place."""
    e1 = re.split(r'[,;]', en or '', 1)[0]
    z1 = re.split(r'[，；,;]', zh or '', 1)[0]
    # a row that says the prop leaves the hand ("slips from his fingers to the floor", 从他手里滑落) is
    # no hand row: the prop is never "in his hand at the end" against its own state
    if (e1 and LEAVE_HAND_EN.search(e1)) or (z1 and LEAVE_HAND_ZH.search(z1)):
        return False
    if (e1 and WORN_EN.search(e1)) or (z1 and WORN_ZH.search(z1)):
        return False        # worn ("on @ingrid's hands", "round her neck"): on the body, never held
    return bool(RX['grip_hand_en'].search(e1) or RX['grip_hand_zh'].search(z1))


WORN_EN = re.compile(r"^\s*(?:worn\b|(?:on|over)\s+(?:both\s+of\s+)?(?:his|her|their|its|@[\w-]+\s?(?:'s|’s)|[A-Z]\w*(?:'s|’s))\s+"
                     r"(?:(?:left|right|two|bare)\s+)?(?:hands?|head|face|feet|foot|shoulders?|nose|wrists?|fingers?|arms?|ears?|eyes)\b|"
                     r"(?:round|around)\s+(?:his|her|their|@[\w-]+\s?(?:'s|’s)|[A-Z]\w*(?:'s|’s))\s+(?:neck|wrist|waist|head))", re.I)
WORN_ZH = re.compile(r'^\s*(?:戴在|穿在|套在|系在|围在|挂在[^，；]{0,8}脖子)')


LEAVE_HAND_EN = re.compile(r"\b(?:from|out of|off)\s+(?:(?:his|her|their|its|the|@[\w-]+(?:'s|’s)?|[A-Z]\w*(?:'s|’s))\s+)?"
                           r"(?:hands?|fingers?|fists?|grip|grasp|palms?)\b|\b(?:slips?|slipped|slipping|drops?|dropped|dropping|"
                           r"falls?|fell|falling|lets? go|let go|tumbles?|tumbled)\b|\b(?:under|beneath|below|by|near|beside|next to)\s+"
                           r"(?:his|her|their|its|@[\w-]+(?:'s|’s)?)\s+(?:hands?|fingers?|fingertips?|palms?)\b", re.I)
LEAVE_HAND_ZH = re.compile(r'从[^，；。]{0,8}(?:手里|手中|手上|指间|指尖|手指|掌心)|滑落|脱手|松手|掉到|掉在|掉了|落到地|落在地|跌落|'
                           r'(?:手指|手|指尖)(?:下|底下|下面|边|旁边)的')   # under or beside the hand is a place


def row_holders(sc, key, t0, t1):
    """every person a state row of the prop puts it in the hand of, over [t0, t1) (a hand-over inside a shot, or the
    STATES table of LOCKS): L21 reads a hand claim of any of them as a timed state, never a contradiction."""
    pv = sc.props.get(key) if isinstance(sc.props.get(key), dict) else {}
    out = []
    for r in pv.get('states') or []:
        if isinstance(r, list) and len(r) >= 3 and isinstance(r[1], (int, float)) and isinstance(r[2], (int, float)) \
                and r[1] < t1 and r[2] > t0:
            h = row_holder(sc, key, (max(float(r[1]), t0) + min(float(r[2]), t1)) / 2.0)
            if h and h not in out:
                out.append(h)
    return out


def row_holder(sc, key, t):
    """the person a prop's state row puts it with at second t, when the row is a hand row ("in
    @frances 's hands", "in Tane's hands", "clutched to Felix's chest", "被Felix伸直胳膊递向Noor", "在 @ada 手里"): the
    possessive owner first, else the person the row's hold verb belongs to; never the person it is held out to. The
    English row is read first (the same holder in both languages), then the Chinese one. None: no row, no hand, nobody
    named."""
    r = state_row(sc, key, t)
    if not r:
        return None
    en, zh = canon(r[3]), T(r[3], 'zh') if isinstance(r[3], dict) else (r[3] if RX['han'].search(str(r[3] or '')) else '')
    if RX['han'].search(en or ''):
        en = ''
    if not hand_row(en, zh):
        return None
    cands = [p for p in sc.people if not sc.is_animal(p) and sc.P(p).get('kind') != 'group']
    names = []
    for p in cands:
        ns = {p}
        for lg in ('en', 'zh'):
            nm = T(sc.P(p).get('name'), lg)
            if nm:
                ns.add(nm)
                ns.add(re.split(r'[\s·・]', nm)[0])
        names += [(n, p) for n in ns if n and len(n) >= 2 and n.lower() not in ('the', 'his', 'her')]
    names.sort(key=lambda x: -len(x[0]))

    def hits(text, zh_):
        out = []
        for n, p in names:
            pat = re.escape(n) if (zh_ and RX['han'].search(n)) or n.startswith('@') else r'(?<![A-Za-z@])' + re.escape(n) + r'(?![A-Za-z_])'
            for m in re.finditer(pat, text):
                out.append((m.start(), m.end(), p))
        return sorted(out)
    if en:
        hs = hits(en, False)
        for a, e, p in hs:
            if re.match(r"\s*(?:'s|’s)\b", en[e:]) and not ROW_TO_EN.search(en[:a]):
                return p
        for a, e, p in hs:
            if re.match(r'\s*(?:holding|holds|carries|carrying|grips|gripping|clutches|clutching)\b', en[e:], re.I) or \
                    re.search(r'\bby\s*$', en[:a]):
                return p
    if zh:
        for a, e, p in hits(zh, True):
            if not ROW_TO_ZH.search(zh[max(0, a - 3):a]):
                return p
    return None


def prop_place(sc, key, t):
    """where a prop's state row puts it at second t when that is not a hand (a pocket, a table, a bag), in the
    build language; None when no row covers t or the row puts it in a hand."""
    pv = sc.props.get(key)
    rows = [r for r in ((pv.get('states') if isinstance(pv, dict) else None) or [])
            if isinstance(r, (list, tuple)) and len(r) > 3 and isinstance(r[1], (int, float)) and isinstance(r[2], (int, float))]
    for r in rows:
        if r[1] <= t < r[2] or (r is rows[-1] and t >= r[2] - 1e-6 and t <= r[2] + 1):
            w = canon(r[3]) + ' ' + T(r[3], 'zh')
            if not w.strip() or hand_row(canon(r[3]) if not RX['han'].search(canon(r[3])) else '', T(r[3], 'zh')):
                return None     # the first clause decides (hand_row)
            return zh_loc(sc, sc.T(r[3]).strip().rstrip('.。'))
    if not rows and isinstance(pv, dict) and not any(isinstance((b.get('props') or {}).get(key), dict) for b in (sc.beats_all or [])):
        # a prop with no state rows that no beat moves stays where the spec puts it (`on`, "round
        # his neck", "the cutting table"), unless that is a hand; the pronoun of its holder becomes the holder's tag
        on = pv.get('on') or (sc.things.get(key) or {}).get('on')
        w = canon(on) + ' ' + T(on, 'zh') if on else ''
        if not w.strip() or RX['grip_hand_en'].search(w) or RX['grip_hand_zh'].search(w):
            return None
        w = own_pron(sc, sc.T(on).strip().rstrip('.。'), pv.get('holder'))
        if sc.lang == 'en' and w and not ON_PREP_EN.match(w):
            w = 'on ' + w       # `on` is the surface it rests on: "the will on the table at the head"
        return zh_loc(sc, w)
    return None


ON_PREP_EN = re.compile(r'(?:on|onto|in|inside|into|at|under|underneath|beneath|beside|by|near|next to|round|around|over|'
                        r'against|across|along|behind|between|in front of|on top of|upon|among|hanging|lying|leaning|'
                        r'propped|tucked|resting|standing|stuck|pinned|wedged|balanced)\b', re.I)


def prop_state(sc, key, t):
    """the words of the prop's state row that covers second t, in the build
    language, or None."""
    pv = sc.props.get(key)
    rows = [r for r in ((pv.get('states') if isinstance(pv, dict) else None) or [])
            if isinstance(r, (list, tuple)) and len(r) > 3 and isinstance(r[1], (int, float)) and isinstance(r[2], (int, float))]
    for r in rows:
        if r[1] <= t < r[2] or (r is rows[-1] and t >= r[2] - 1e-6 and t <= r[2] + 1):
            return (sc.T(r[0]) or '').strip() or None
    return None


def prop_state_hand(sc, key, t):
    """True when the prop's state row that covers second t puts it in a hand."""
    pv = sc.props.get(key)
    for r in ((pv.get('states') if isinstance(pv, dict) else None) or []):
        if isinstance(r, (list, tuple)) and len(r) > 3 and isinstance(r[1], (int, float)) and isinstance(r[2], (int, float)) \
                and r[1] <= t < r[2]:
            w = canon(r[3]) + ' ' + T(r[3], 'zh')
            return bool(RX['grip_hand_en'].search(w) or RX['grip_hand_zh'].search(w))
    return False


def own_pron(sc, text, who):
    """The first his/her/their (他/她) of a place phrase written for the holder becomes the holder's tag ("round his neck"
    -> "round @samuel 's neck"), when the holder's pronoun matches."""
    if not who or not sc.is_person(who) or not text:
        return text
    pr = sc.P(who).get('pronoun') or 'they'
    if RX['han'].search(text):
        w = {'he': '他', 'she': '她'}.get(pr)
        return text.replace(w, ' %s ' % sc.label(who), 1) if w and w in text else text
    w = {'he': 'his', 'she': 'her', 'they': 'their'}.get(pr)
    return re.sub(r'\b%s\b' % w, sc.label(who) + " 's", text, count=1) if w else text


ZH_LOC_HEAD = re.compile(r'^(?:在|正在|还在|仍在|已经|从|往|向|朝|被|由|放|挂|插|搁|靠|摆|立|躺|压|搭|握|拿|夹|套|戴|系|别|揣|塞|装|铺|盖|落|'
                         r'贴|攥|捏|抱|捧|扣|垂|架|顶|按|停|浮|漂|飘|吊|绑|捆|钉|嵌|卡|藏|锁|关|留|搭|递|甩|掉|断|收|摊|合|开|关|叠|折|卷)')
ZH_LOC_TAIL = re.compile(r'(?:上|里|下|旁|边|中|内|外|前|后|底下|旁边|身上|手里|怀里|腿上|膝上|口袋里|兜里)$')


def zh_loc(sc, where):
    """a bare place in Chinese takes its 在 ("她腰侧的皮带上" -> "在她腰侧的皮带上"); a place that
    already opens on a verb or a preposition stays."""
    if sc.lang != 'zh' or not where or not RX['han'].search(where):
        return where
    if ZH_LOC_HEAD.match(where) or not ZH_LOC_TAIL.search(where):
        return where
    # a place that carries its own placing verb (白白地落在…地板上, 平放在桌上) takes no second 在
    if re.search(r'[落放躺摆挂掉搁扔插靠立停堆铺夹塞揣压垂泡浮漂晾]在', where):
        return where
    return '在' + where


def thing_in(sc, b, clause):
    """Does this clause name the shot's thing (its key, its label in either language, or 'it')?"""
    low = clause.lower()
    names = [b.thing_key or '', canon(b.thing_c), T(b.thing_c, 'zh') if isinstance(b.thing_c, dict) else '', b.thing or '']
    if b.thing_key:
        th = sc.things.get(b.thing_key) or {}
        for k in ('tag', 'name'):
            names += [T(th.get(k), 'en'), T(th.get(k), 'zh')]
    for n in names:
        n = (n or '').strip()
        if not n:
            continue
        if RX['han'].search(n):
            if n in clause:
                return True
            continue
        words = [w for w in re.findall(r'[a-z]+', n.lower()) if len(w) >= 3 and w not in ('the', 'and', 'one', 'two')]
        if words and words[-1] in low:
            return True
    return bool(re.search(r'\bit\b|它', low))


def insert_holder(sc, b):
    """who holds the thing in this shot, by the spec's own words: the person whose clause grips it (the clause's
    subject), else the prop's holder when the beat or the prop's state puts it in a hand. None: the thing lies on its
    own surface, and the insert shows no hand."""
    present = [p for p in dict.fromkeys([b.who, b['with']] + list(sc.cast) + list(sc.extras)) if p and p in sc.people]
    owner, gripped = None, False
    for t in (sc.T(b.get('do')) or '', b.do_c or ''):
        subject = b.who
        for clause in re.split(r'[,;.，；。]', t):
            refs = person_refs(sc, clause, present)
            if refs:
                subject = refs[0][1]
            if (RX['grip_hand_en'].search(clause) or RX['grip_hand_zh'].search(clause)) and thing_in(sc, b, clause):
                gripped = True
                # the hand named with its owner ("the pad on @teo 's left hand") is that person's hand,
                # whoever the clause's subject is
                pos_owner = possessive_hand(sc, clause, present)
                cand = pos_owner or subject
                if owner is None and cand and sc.is_person(cand) and not sc.is_animal(cand):
                    owner = cand
    if b.hands_who and owner is None:
        owner = b.hands_who
    key = b.thing_key
    h = None
    if key:
        h = holder(sc, key, b.i) or holder(sc, key, b.i, at_end=False)
        pv = sc.props.get(key)
        for r in (pv.get('states') if isinstance(pv, dict) else None) or []:
            if len(r) > 3 and isinstance(r[1], (int, float)) and isinstance(r[2], (int, float)) and r[1] <= b.ts < r[2]:
                w = canon(r[3]) + ' ' + T(r[3], 'zh')
                if RX['grip_hand_en'].search(w) or RX['grip_hand_zh'].search(w):
                    gripped = True
    if b.hands and not gripped:
        gripped = True      # the hands that work the thing are in the insert
    if not gripped and key and h and sc.is_person(h) and not sc.is_animal(h) and prop_place(sc, key, b.ts) is None:
        # 4.0 B49 (F3: a carried bag shown lying on its rack): a prop a person carries is in that person's hand in the
        # insert, unless its state row puts it somewhere else or the beat lays it on a surface
        do = sc.T(b.get('do')) or ''
        lies = re.search(r'\b(?:lies|lying|rests?|resting|sits?|sitting|lays?|laid|left|stands?)\b', do, re.I) and \
            RX['surface_' + ('zh' if RX['han'].search(do) else 'en')].search(do)
        if not lies:
            gripped = True
            owner = owner or h
    if not gripped:
        return None
    if key and b.ts is not None and b.te is not None:
        # the state row that puts the thing in someone's hand during the insert names the hand
        # ("held out toward Noor in Felix's hand": Felix's hand, whoever the beat's clause is about)
        rh = row_holder(sc, key, (float(b.ts) + float(b.te)) / 2.0)
        if rh:
            return rh
    for c in (owner, h, b.who, b['with']):
        if c and sc.is_person(c) and not sc.is_animal(c):
            return c
    return None


POSS_HAND_EN = re.compile(r"(@[A-Za-z0-9_]+|\bhis\b|\bher\b|\btheir\b)\s*(?:'s|’s)?\s+(?:own\s+)?(?:left\s+|right\s+|gloved\s+)?(?:hand|fist|palm|fingers|glove)s?\b", re.I)
POSS_HAND_ZH = re.compile(r'(@[A-Za-z0-9_]+)\s*的(?:左|右)?(?:手|拳|掌)')


def possessive_hand(sc, clause, present):
    """The person whose hand a clause names with its owner ('on @teo 's left hand', 'in his hand', '@ines 的右手')."""
    for rx in (POSS_HAND_ZH, POSS_HAND_EN):
        m = rx.search(clause)
        if not m:
            continue
        w = m.group(1)
        if w.startswith('@'):
            return w if w in sc.people else None
        kind = PRON_KIND.get(w.lower())
        cand = [p for p in present if (sc.P(p).get('pronoun') or 'they') == kind]
        return cand[0] if len(cand) == 1 else None
    return None


def surface_of(sc, b):
    """The thing's own surface: the prop's `on`, its state's place, a surface the beat names, the place's lower thing,
    the ground."""
    key = b.thing_key
    for src in ((sc.props.get(key) if key else None), (sc.things.get(key) if key else None)):
        if isinstance(src, dict) and src.get('on'):
            return sc.T(src['on'])
    if key:
        pv = sc.props.get(key)
        for r in (pv.get('states') if isinstance(pv, dict) else None) or []:
            if len(r) > 3 and isinstance(r[1], (int, float)) and isinstance(r[2], (int, float)) and r[1] <= b.ts < r[2]:
                w = sc.T(r[3])
                if not (RX['grip_hand_en'].search(w) or RX['grip_hand_zh'].search(w)):
                    return re.sub(r'^(?:on|onto|in|inside|under)\s+', '', w.strip(), flags=re.I).rstrip('上')
    do = sc.T(b.get('do')) or ''
    m = RX['surface_' + ('zh' if RX['han'].search(do) else 'en')].search(do)
    if m and not RX['tag'].search(m.group(1)) and not surface_names_self(sc, b, m.group(1)):
        if key and not getattr(sc, '_on_tip_' + key, False):
            setattr(sc, '_on_tip_' + key, True)
            sc.tips.append('shot %d: the insert surface of %s was read from the beat ("%s"); give the prop its `on` in props.'
                           % (b.i + 1, key, m.group(1).strip()))
        return m.group(1).strip()
    su = sc.setups.get(b.setup, {})
    return sc.T(su.get('lower') or sc.place.get('lower') or sc.place.get('ground')) or T(lib()['v351']['insert']['surface_default'], sc.lang)


def surface_names_self(sc, b, surface):
    """a surface read from the beat that names the thing itself, or any person or
    animal of the scene, is not a surface."""
    names = []
    if b.thing_key:
        names += thing_names(sc).get(b.thing_key, [])
    names += [canon(b.thing_c), T(b.thing_c, 'zh') if isinstance(b.thing_c, dict) else '', b.thing or '']
    if names_in(surface, [n for n in names if n]):
        return True
    return bool(named_people(sc, surface, [p for p in sc.people]))


def surface_dup(surface, thing):
    """a thing that already names its surface takes no second one."""
    if not surface or not thing:
        return False
    if re.search(r'[上里]的', thing) or re.search(r'\b(?:on|in|inside|upon|across)\s+(?:the|a|an|its|her|his|their)\b', thing, re.I):
        return True     # the thing already says where it lies
    if RX['han'].search(surface):
        head = surface.rstrip('上')[-2:]
        return bool(head) and (head + '上') in thing
    ws = [w for w in re.findall(r'[a-z]+', surface.lower()) if w not in ('the', 'a', 'an', 'its', 'own', 'of')]
    return bool(ws) and bool(re.search(r'\b(?:on|onto|upon|across)\s+(?:the\s+|a\s+|its\s+)?(?:\w+\s+){0,3}' + re.escape(ws[-1]) + r'\b', thing.lower()))


def hand_of(sc, tag):
    """The holder's own hand, named: the bible's hand_look, the one hand of a one-armed person, a child's small hand."""
    P = sc.P(tag)
    lang = sc.lang
    if P.get('hand_look'):
        return sc.T(P['hand_look'])
    if sc.one_armed(tag):
        return fill(T(lib()['words']['only_hand'], lang), side=side_word(sc.arm_side(tag), lang))
    blob = ' '.join(canon(P.get(k)) + ' ' + T(P.get(k), 'zh') for k in ('name', 'tag', 'design', 'ref', 'age'))
    if RX['child'].search(blob):
        return fill(T(lib()['v351']['insert']['child_hand'], lang), hand=sc.hand(tag))
    return sc.hand(tag)


def swap_words(text, pairs, **kw):
    for pat, rep in pairs:
        text = re.sub(pat, fill(rep, **kw), text)
    return text


def sing_limbs(sc, tag, text, lang=None):
    """a one-armed person's limbs are singular in every template ("the arm", never "the arms")."""
    if not text or not sc.one_armed(tag):
        return text
    lang = lang or ('zh' if RX['han'].search(text) else 'en')
    return swap_words(text, lib()['v351']['one_arm'][lang])


def animal_text(sc, tag, text, part):
    """An animal's body in a template: hooves or paws, a muzzle, a mane or a coat; never hands."""
    if not text or not sc.is_animal(tag):
        return text
    lang = 'zh' if RX['han'].search(text) else 'en'
    A = lib()['v351']['animal']
    c = sc.animal_class(tag)
    if part == 'light_swap' and c == 'hoofed' and lang == 'zh' and not ZG.has_mane(animal_species_zh(sc, tag)):
        return swap_words(text, A['light_swap_nomane']['zh'])     # a cow has no mane
    return swap_words(text, A[part][c][lang])


LOW_HEIGHT = {'knee': ('knee', '膝盖'), 'hip': ('hip', '腰胯'), 'chest': ('chest', '胸口'), 'shoulder': ('shoulder', '肩膀'),
              'eye': ('eye', '眼睛')}


def rack_verb(sc, b):
    """(the English verb, the Chinese verb) by which the beat's own words bring its thing toward the camera
    (lifts, holds up, holds out, shows; 举起, 递出), never a negated one ("without lifting it"); (None, None) otherwise."""
    FC = lib()['v40_auto']['focus']
    en = zh = None
    for c in re.split(r'[,;.]', b.do_c or ''):
        if not thing_in(sc, b, c):
            continue
        for pat, verb in FC['verbs_en']:
            m = re.search(pat, c, re.I)
            if m and not re.search(FC['negation'], c[:m.start()], re.I):
                en = verb
                break
        if en:
            break
    for c in re.split(r'[，；。]', b.do_z or ''):
        for pat, verb in FC['verbs_zh']:
            m = re.search(pat, c)
            if m and not re.search(FC['negation'], c[:m.start()]):
                zh = verb
                break
        if zh:
            break
    return en, zh


def height_words(sc, b, key=None, tail=True):
    """the camera height in metres from the ground ("the lens about half a metre above the ground,
    tilted up"), read for the posture of the frame's subject; never a body part. A high set-up the plan builds says its own metres."""
    H = lib()['v403']['heights']
    lang = sc.lang
    key = key or b.height
    su = sc.blk.setups.get(b.setup) if sc.blk else None
    if su and su.get('synth') == 'wide':
        key = 'high' if su.get('mode', 'high') == 'high' else ('high_in' if su.get('mode') == 'ceiling' else 'corner_in')
        return fill(T(H[key], lang), m=('%g' % su['h']), tilt=su['tilt'])
    fw = b.get('fwho') or b.who
    pose = sc.blk.pose(fw, (float(b.ts) + float(b.te)) / 2.0) if sc.blk and fw in sc.blk.tags else None
    row = H['m'].get(pose or 'stands') or H['m']['stands']
    m = row.get(key, row['chest'])
    mw = T(H['half'], lang) if abs(m - 0.5) < 1e-6 else fill(T(H['metres'], lang), m=('%g' % m))
    tw = T(H['up'], lang) if key in ('knee', 'hip') and b.angle == 'low_under' else (T(H['down'], lang) if key == 'above' else '')
    return fill(T(H['lens'], lang), m=mw) + (tw if tail else '')


def low_under_words(sc, b, angle_txt, shows, lang):
    """4.0 B38 (u2: FRAME 'at @x 's knee height' and CAMERA 'at @x 's hip height' in one shot; 'the floor out of frame'
    over an action on the floor): the low angle names the shot's own height (pick_height, the one source), and keeps the
    floor out of frame only when nothing happens on the ground."""
    h = b.height if b.height in LOW_HEIGHT else 'knee'
    if h != 'knee':
        angle_txt = angle_txt.replace('knee height', LOW_HEIGHT[h][0] + ' height').replace('膝盖的高度', LOW_HEIGHT[h][1] + '的高度')
    # the height in metres from the ground, never a body part of the person in the frame
    hw = height_words(sc, b, h, tail=False)
    angle_txt = re.sub(r"at \S+ ?'s (?:knee|hip|chest|shoulder|eye) height", hw, angle_txt)
    angle_txt = re.sub(r'视点低到 ?\S+? ?(?:膝盖|腰胯|胸口|肩膀|眼睛)的高度', '视点低到' + re.sub(r'^镜头', '', hw), angle_txt)
    do = (b.do_c or '') + ' ' + (b.do_z or '')
    if RX['ground_en'].search(b.do_c or '') or RX['ground_zh'].search(b.do_z or '') or \
            (fg_words(sc.place.get('ground')) & fg_words(do) if sc.place.get('ground') else False):
        shows = re.sub(r',?\s*the floor out of frame', '', shows)
        shows = re.sub(r'[，,]?\s*地面不在画面里', '', shows)
    return angle_txt, shows


def animal_face(sc, tag, text):
    """the human face words of a template turned into an animal's head, muzzle and coat, clause by clause: only
    in clauses about the animal (its tag first, or no tag at all), so a person named in the same block keeps a face."""
    if not text or not sc.is_animal(tag):
        return text
    lang = 'zh' if RX['han'].search(text) else 'en'
    pairs = lib()['v40_auto']['animal']['face_swap'][lang]
    pieces = re.split(r'([;；。]|\.\s)', text)
    for k in range(0, len(pieces), 2):
        tags = [t for t in RX['tag'].findall(pieces[k]) if t in sc.people]
        if tags and tags[0] != tag:
            continue
        for pat, rep in pairs:
            pieces[k] = re.sub(pat, rep, pieces[k], flags=re.I if lang == 'en' else 0)
    return ''.join(pieces)


def render_shot(sc, b):
    L = lib()
    lang = sc.lang
    ANG = dict(L['angles'])
    ANG.update(L['angles_forced'])
    A = ANG[b.angle]
    M = L['moves'].get(b.move, {})
    if M.get('pov_only') and A['class'] != 'pov' and not b.move_text:
        # a POV-only move forced onto another angle becomes the plain push in
        sc.fixes.append(('shot %d' % (b.i + 1), 'F-MOVE', '%s on the %s angle' % (b.move, b.angle),
                         'step_in (%s needs the POV angle)' % b.move))
        b.move = 'step_in'
        M = L['moves']['step_in']
    V351 = L['v351']
    fw, fn = (b.get('fwho') or b.who), (b.get('fnear') if b.get('fwho') else b['with'])
    who, near = sc.label(fw), sc.label(fn) if fn else ''
    bh_name, miv = geo_marks(sc, b)
    if b.who is None:
        # a scene with no people: the shot's subject is its thing, else a landmark of the place; 4.0: a
        # mark this set-up sees, else the set-up's own words, never a landmark picked by the shot's index alone
        lm0 = sc.place.get('landmarks') or []
        who = b.thing or (miv[0][0] if miv else '') or sc.T(su_of(sc, b).get('landmark') or su_of(sc, b).get('behind')) or \
            (sc.T(lm0[b.i % len(lm0)]) if lm0 else '') or sc.T(sc.place.get('name')) or sc.T(sc.place.get('card'))
    third, other = side_word(b.third, lang), side_word(b.other, lang)
    mass, nside = side_word(b.mass, lang), side_word(b.nside, lang)
    su = sc.setups.get(b.setup, {})
    if is_exterior(sc):
        up = sky_words(sc)
    else:
        # indoors a low view looks up at the ceiling (the place's own `ceiling` words when it has them), never a sky
        ce = sc.place.get('ceiling')
        up = (sc.T(ce) if isinstance(ce, (str, dict)) else '') or T(L['words']['ceiling'], lang)
    over = sc.T(sc.place.get('overhead')) or (b.thing if b.thing else up)
    ground = sc.T(sc.place.get('ground')) or T(L['words']['floor'], lang)
    lm = sc.place.get('landmarks') or []
    # what stands behind the action comes from this set-up's own view (the plan's marks in view, else the
    # set-up's own words), never a landmark picked by the shot's index
    bgs = [nm for nm, sd, k in miv if nm != b.held_by and nm != bh_name]
    bg = (bgs[0] if bgs else bh_name) or sc.T(su.get('behind')) or (near or b.held_by)
    opening = sc.T(su.get('opening')) or geo_opening(sc, b) or \
        ('' if (sc.blk and sc.blk.marks) else sc.T((sc.place.get('openings') or [''])[0]))
    glass = sc.T(su.get('glass') or (sc.place.get('glass') or [''])[0])
    mirror = sc.T(su.get('mirror') or (sc.place.get('mirrors') or [''])[0])
    glows = sc.place.get('glows') or []
    if sc.newlight:
        glows = [g.get('what') for g in (sc.place['light'].get('glows') or []) if isinstance(g, dict)] or [sc.place['light']['key'].get('what')]
    glow = sc.T(glows[b.i % len(glows)]) if glows else T(L['light']['defaults']['glow'], lang)
    hand = sc.hand(b.who)
    if A['class'] == 'insert' and sc.one_armed(b.who):
        hand = fill(T(L['words']['only_hand'], lang), side=side_word(sc.arm_side(b.who), lang))
    nh = sc.arm_side(fn) if fn else None      # the arm of the frame's partner (along_arm: the arm's owner)
    nhand = T(L['words']['arm_side'][nh], lang) if nh in ('left', 'right') else ''
    vh = sc.arm_side(b.who)
    vhand = T(L['words']['hand_side'][vh], lang) if vh in ('left', 'right') else T(L['words']['own_hand'], lang)
    thing = b.thing or (miv[0][0] if miv else '') or sc.T(su.get('landmark') or su.get('behind')) or (sc.T(lm[0]) if lm else '')
    target = b.target or near or thing
    pwho = who
    if A.get('pin_who') == 'reflection':
        pwho = fill(T(L['words']['reflection_of'], lang), who=who)
    elif A.get('pin_who') == 'target':
        pwho = target
    left_t = right_t = ''
    if fn:
        if b.third == 'left':
            left_t, right_t = who, near
        else:
            left_t, right_t = near, who
    if b.angle == 'opener' and len(b.get('order') or []) >= 2:
        left_t, right_t = sc.label(b.order[0]), sc.label(b.order[-1])     # the opener: the outermost two, left to right
    V = dict(who=who, near=near, nside=nside, mass=mass, deg=A.get('deg', 45), toward=b.toward, other=other,
             third=third, nhand=nhand, left=left_t, right=right_t, bg=bg, over=over, ground=ground, thing=thing,
             fg=b.fg or (near or T(L['light']['defaults']['glow'], lang)), opening=opening, glass=glass, glow=glow,
             mirror=mirror, viewer=who, target=target, vhand=vhand, hand=hand, held_by=b.held_by, pwho=pwho,
             placename=sc.T(sc.place.get('name')) or sc.T(sc.place.get('card')) or '')
    # 3.5.1 inserts: the thing on its own surface; a hand only when someone holds it, and then that person's own hand
    free = False
    b.insert_hand = None
    if A['class'] == 'insert' or b.size == 'insert' or (b.move == 'detail_to_face' and b.thing):
        hw = insert_holder(sc, b)
        if hw:
            b.insert_hand = hw
            if A['class'] == 'insert' or b.size == 'insert':
                V['who'] = sc.label(hw)
                V['hand'] = hand_of(sc, hw)
            else:
                # a detail_to_face move on a person's angle: the hand is named for the move only, the angle
                # keeps its own subject (along_arm's swapped subject was overwritten by the holder)
                V['mv_who'] = sc.label(hw)
                V['mv_hand'] = hand_of(sc, hw)
        else:
            free = True
            V['surface'] = surface_of(sc, b)
    b.free_insert = free and (A['class'] == 'insert' or b.size == 'insert')
    # 9:16: the lower quarter of the tall frame holds a thing of the place (the platform's buttons sit there)
    lower = sc.T(su.get('lower') or sc.place.get('lower'))
    if not lower and near and A['class'] not in ('shoulder', 'depth', 'two') and b.held_by and b.held_by.startswith(near):
        lower = fill(T(L['words']['lower_shoulder'], lang), near=near)
    V['lower'] = lower or ground
    blocks = {}
    blocks['HEAD'] = L2('format.shot', lang, n=b.i + 1, a=b.ts, b=b.te, s=b.setup)
    # FRAME: angle first, then what the frame shows, the size, the placement
    ins_free = b.free_insert
    if ins_free and A['class'] != 'insert' and '{hand}' in T(A, lang):
        V['hand'] = T(L['words']['hand'], lang)
    free_t = A['free'] if (ins_free and A.get('free')) else None
    if free_t and surface_dup(V.get('surface', ''), V.get('thing', '')):
        free_t = lib()['v353']['surface']['macro_self' if b.angle == 'macro' else 'free_self']
    angle_txt = fill(T(free_t or A, lang), **V)
    shows = fill(T((A.get('free_shows') if ins_free and A.get('free_shows') else A.get('shows', '')), lang), **V)
    shows = sing_limbs(sc, b.who, shows, lang)
    if b.angle == 'opener' and not (b.get('order') or []):
        OD = L['v401']['opener']     # an opener before anyone has come in shows the empty place
        angle_txt, shows = T(OD['angle_none'], lang), T(OD['shows_none'], lang)
    elif b.angle == 'opener':
        # 1.3.0: the service shot from a set-up of its own (the high wide W, else the far three-quarter), never the
        # card's viewpoint or composition: the card is a reference of the place, never a frame
        O3 = L['v403']['opener']
        hi_ = bool(sc.blk and b.setup in sc.blk.setups and sc.blk.setups[b.setup].get('high') and O3.get('angle_high'))
        angle_txt, shows = T(O3['angle_high' if hi_ else 'angle'], lang), T(O3['shows'], lang)
    if b.angle == 'low_under':
        angle_txt, shows = low_under_words(sc, b, angle_txt, shows, lang)
    sz = L['sizes'][b.size]
    if ins_free:
        sz = V351['insert']['size_free']
    size_txt = T({'en': sz['en_v'], 'zh': sz['zh_v']} if sc.vertical else sz, lang)
    if b.size == 'close' and lang == 'zh' and not ins_free and close_word_mode(sc.spec) == 'texie' \
            and size_txt.startswith('近景'):
        size_txt = '特写' + size_txt[2:]      # 2.4.3: close_word texie
    if A['class'] == 'pov' and not b.target_person and not b.thing and not ins_free:
        size_txt = ''       # a POV of what the words look at (ravens, a skyline): no person-size words
    NB = lib()['v353']['nobody']
    if b.who is None and not ins_free:
        nz = NB['wide'] if b.size == 'wide' else NB['size']
        size_txt = fill(T({'en': nz['en_v'], 'zh': nz['zh_v']} if sc.vertical else nz, lang), who=who)
    form = A.get('form', 'pin')
    if b.who is None and form not in ('wide', 'insert'):
        form = 'insert'
        V['thing'] = who
    if A['class'] == 'two':
        form = 'two'
    if b.angle == 'opener':
        # the wide opener: two or more people left and right, small but readable; one person small in
        # the wide; nobody yet: the place itself
        no = len(b.get('order') or [])
        form = 'open' if no >= 2 else ('wide' if no == 1 else 'open_none')
    if A.get('pin_who') == 'target' and not b.target_person:
        form = 'insert'
        V['thing'] = target
    V['peyes'] = T(L['words']['reflected_eyes'], lang) if A.get('pin_who') == 'reflection' else \
        fill(T(L['words']['eyes_of'], lang), who=pwho)
    if sc.vertical:
        if b.angle == 'opener' and form == 'open':
            pk = 'v_open'
        elif b.angle == 'opener' and form == 'open_none':
            pk = 'open_none'
        elif form == 'two':
            pk = 'v_two'
        elif form == 'wide':
            pk = 'v_wide'
        elif form == 'insert':
            pk = 'v_insert'
        elif A['class'] in ('shoulder', 'depth') and near:
            pk = 'v_mass'
        elif b.size in ('close', 'tight'):
            pk = 'v_close'
        else:
            pk = 'v_pin'
    else:
        pk = form
    pin = fill(T(L['placements'][pk], lang), **V)
    # 1.3.0 living blocking: a person who walks during the shot is followed by the frame, the face kept on its third;
    # the still wording ("for the entire shot") stays for people who stay put
    if b.angle != 'opener' and (pk + '_move') in L['placements'] and \
            moves_in_shot(sc, b, None if pk == 'two' else b.who):
        pin = fill(T(L['placements'][pk + '_move'], lang), **V)
    if b.angle == 'opener' and pk == 'open':
        pin = fill(T(L['v403']['opener']['open'], lang), **V)      # no "half a second" in the opener
    sep = '；' if lang == 'zh' else '; '
    # WHERE after the size: the set-up in place words, every present person left to right
    # with their place, third and view, the mark behind the face, the marks this set-up really sees
    where = where_text(sc, b, A).rstrip('.。')
    if sc.blk and where and b.setup in sc.blk.setups and A['class'] not in ('pov', 'insert'):
        for x in req_speakers(sc, b):
            wg = window_gaze(sc, b, x)
            if wg and window_ahead(sc, b, b.setup, x, wg):
                # say it, so the frame is not drawn from behind the head toward the window
                where += ('；' if lang == 'zh' else '; ') + fill(T(L['v401']['window']['face'], lang), who=sc.label(x),
                                                              poss=sc.pron(x, 'pos') if lang == 'en' else '', window=sc.blk._name(wg[0]))
    b.where = where
    if b.centre:
        pin = centre_pin(sc, pk, V)     # the placement of a shot centred on the user's request
    frame = T(L['format']['frame'], lang) + sep.join(x for x in (angle_txt, shows, size_txt, where, pin) if x)
    frame += seen_clauses(sc, b, A)
    if is_action(sc, b) and b.size not in ('insert',):
        frame += T(L['camera']['crop'], lang)
    frame = animal_text(sc, b.who, frame, 'frame_swap')
    frame = animal_face(sc, b.who, frame)
    blocks['FRAME'] = frame + ('。' if lang == 'zh' else '.')
    # VIEW
    vw = L['views'][b.view]
    if b.get('opener') and b.size == 'wide':
        vw = L['v401']['opener']['view']      # the opener's view is a wide of the place, not "close to the face"
    vtxt = fill(T({'en': vw['en_num'], 'zh': vw['zh_num']} if (sc.numbers and 'en_num' in vw) else vw, lang),
                fg=b.fg or (near or T(L['light']['defaults']['glow'], lang)), who=who)
    if b.angle == 'opener' and sc.opener and sc.opener.get('dist'):
        # the opener's view is a wide of its own set-up, from its own distance (never the card's view, never a close-in wide)
        O3 = L['v403']['opener']
        hi_ = bool(sc.blk and b.setup in sc.blk.setups and sc.blk.setups[b.setup].get('high') and O3.get('view_high'))
        vtxt = fill(T(O3['view_high' if hi_ else 'view'], lang), d=max(1, int(round(sc.opener['dist']))))
        if b.fg and b.fg == b.held_by:
            vtxt += fill(T(L['format']['fg_clause'], lang), fg=b.fg, other=other)
    elif (not A.get('near_layer')) and b.fg and b.view not in ('18', '10') and A['class'] not in ('wide', 'insert', 'high'):
        if b.fg == b.held_by:
            vtxt += fill(T(L['format']['fg_clause'], lang), fg=b.fg, other=other)
    # the landmark readable in the depth is the set-up's own one, else a mark the plan puts in this view
    # (behind the face first); never a landmark picked by the shot's index, never one behind the lens
    lmt = sc.T(su.get('landmark')) if su.get('landmark') else ''
    if lmt and sc.blk and sc.blk.marks and b.setup in sc.blk.setups:
        # the set-up's own landmark only when the plan puts that mark in this shot's view
        en_l = canon(su.get('landmark'))
        mk = sc.blk._match_place_zh(en_l) if RX['han'].search(en_l) else sc.blk._match_place(en_l)
        bk_key = sc.blk.behind(b.setup, b.get('fwho') or b.who, blk_mid(sc, b, b.get('fwho') or b.who), shot_hfov(sc, b)) \
            if (b.get('fwho') or b.who) in sc.blk.tags else None
        if mk in sc.blk.marks and mk not in [k for _, _, k in miv] and mk != bk_key:
            lmt = ''
    if not lmt and miv:
        cands = ([bh_name] if bh_name else []) + [nm for nm, sd, k in miv]
        lmt = next((x for x in cands if x and x not in frame and x not in vtxt), '')
    b.view_mark = lmt
    if lmt and A['class'] not in ('insert',) and lmt not in frame and lmt not in vtxt:
        vtxt += fill(T(L['format']['landmark'], lang), lm=lmt)
    if sc.stage and sc.fg_far.get(b.setup) and A['class'] not in ('insert',):
        vtxt += fill(T(V351['fg']['stays'], lang), who=who, stage=sc.T(sc.stage))
    blocks['VIEW'] = T(L['format']['view'], lang) + animal_face(sc, b.who, vtxt) + ('。' if lang == 'zh' else '.')
    # CAMERA: set-up, height, the move with its cause, amplitude, the late catch-up, the contact
    hwho = who
    height = height_words(sc, b) if b.who is not None else T(lib()['v353']['nobody']['heights'][b.height], lang)
    ev, t = event_bits(sc, b)
    if b.move_text:
        move = b.move_text
    else:
        F = T(L['words']['frame'], lang)
        tmpl = T(M['free'] if (free and M.get('free')) else M, lang)
        IM = lib()['v353']['insert_moves']
        if (A['class'] == 'insert' or b.who is None) and b.move in IM:
            tmpl = T(IM[b.move], lang)     # an insert's camera never comes back to a face
        # the camera follows or holds "the two" only with the partner in this frame
        near_in = bool(b['with']) and in_frame(sc, b, b['with'], A) is not False
        them = T(L['words']['the_two'], lang) if near_in else who
        near_m = near if near_in else ''
        mover = b.thing or near_m or fill('{who} \'s ' + T(L['words']['hand'], lang), who=who) if lang == 'en' else (b.thing or near_m or who + '的手')
        # every V key reaches the move template ({viewer} was left unfilled in pov_lean)
        mwho = target if A['class'] == 'pov' else V.get('mv_who') or (V['who'] if b.insert_hand else who)
        if b.move == 'pushed_back' and b.get('approacher'):
            mwho = sc.label(b.approacher)      # the one who steps in is the approach verb's own subject
        mv_extra = {'hand': V['mv_hand']} if V.get('mv_hand') else {}
        evm = dict(ev)
        if b.move == 'blow_rocks' and 'hit' in b.needs:
            # the frame is knocked by the blow at the contact's second, the one ACTION prints
            tc = contact_t(b)
            evm.update(atw=(' at %ss' % fmt_t(tc)) if lang == 'en' else '', atz=('第%s秒，' % fmt_t(tc)) if lang == 'zh' else '')
        move = fill(tmpl, **dict(V, F=F, who=mwho, near=near, **mv_extra,
                                 thing=thing, mover=mover, target=target, fg=b.fg or bg, them=them, surface=V.get('surface', ''), **evm))
        if sc.regime == 'handheld' and M.get('kind') in ('quiet', 'push', 'ride') and '{cause}' not in tmpl and not ev['at']:
            move = fill(T(L['camera']['cause'], lang), cause=ev['cause']) + move
        elif sc.regime == 'handheld' and M.get('kind') in ('quiet', 'push', 'ride') and '{cause}' not in tmpl and ev['at']:
            move = ev['at'] + fill(T(L['camera']['cause'], lang), cause=ev['cause']) + move
        if sc.regime == 'handheld' and M.get('amp'):
            move += fill(T(L['camera']['amp'], lang), frac=T(L['camera']['fracs'][M['amp']], lang))
            low = move.lower()
            if not any(w in low for w in ('late', 'overshoot', ' past', '晚半拍', '冲过头', '过冲')):
                move += T(L['camera']['catch'], lang)
    if sc.regime == 'handheld' and 'hit' in b.needs and b['with'] and b.move_text is None and M.get('kind') != 'participant':
        tc = contact_t(b)
        recv = contact_on(b)
        d = 'right' if (b.third or subject_side(sc, b)) == 'left' else 'left'
        if recv == b.who:
            d = opp(d)
        light_blow = beat_power(sc, b) in ('tap', 'light') or beat_pad(sc, b)
        ck = V351['pad']['camera_contact'] if light_blow else L['camera']['contact']
        move += fill(T(ck, lang), t=fmt_t(tc), dir=side_word(d, lang))
    tail = T(L['tails'][sc.regime], lang)
    if R6.camera() and sc.mode == 'scene' and not b.move_text:
        # one move per shot (move + subject + start framing -> end framing + path + speed or carrier + when), or
        # the framing locked; no micro move, no late catch-up, no fraction of the frame, no knock on the contact
        subj = target if A['class'] == 'pov' else (thing if (A['class'] == 'insert' or b.who is None) else who)
        move, tail = R6.camera_text(sc, b, subj), ''
    if R6.camera() and sc.mode == 'scene' and getattr(b, 'boost_h', None):
        height = R6.boost_height_text(sc, b, height)    # boost: the one status shot off eye level
    blocks['CAMERA'] = fill(T(L['format']['camera'], lang), setup=setup_text(sc, b.setup), height=height) + move + tail
    # LIGHT: face shots from medium up, from the card's sources or the sun in frame terms
    face = b.size in ('medium', 'chest', 'close', 'tight') and A['class'] not in ('insert', 'wide') and not (A['class'] == 'pov' and not b.target_person)
    lt = light_line(sc, b, dict(V, who=target) if A['class'] == 'pov' else V, face)
    if lt:
        subj = b['with'] if A['class'] == 'pov' and b.target_person else b.who
        lt = animal_face(sc, subj, animal_text(sc, subj, sing_limbs(sc, subj, lt, lang), 'light_swap'))
    hs = hour_sky_line(sc)
    if hs:
        lt = (lt.rstrip() + hs) if lt else 'LIGHT — ' + hs.strip()
    if lt:
        blocks['LIGHT'] = twin_rewrite(sc, lt, float(b.ts), float(b.te))
    blocks['VIEW'] = twin_rewrite(sc, blocks['VIEW'], float(b.ts), float(b.te))
    # WEATHER
    wt = weather_line(sc, b, V)
    if wt:
        blocks['WEATHER'] = wt
    # FOCUS
    if b.focus == 'rack' and b.type != 'reveal' and any(b.get('rack_verb') or ()):
        FC = lib()['v40_auto']['focus']
        verb = b.rack_verb[0] if lang == 'en' else b.rack_verb[1]
        tpl = T(FC['rack'] if verb else FC['rack_neutral'], lang)
        blocks['FOCUS'] = fill(tpl, at=ev['at'] if ev['at'] else '', who=who, thing=thing, verb=verb or '')
    elif b.focus == 'rack':
        key = 'focus_reveal' if b.type == 'reveal' else 'focus_rack'
        blocks['FOCUS'] = fill(T(L['format'][key], lang), at=ev['at'] if ev['at'] else '', who=who, thing=thing)
    elif b.focus == 'late':
        blocks['FOCUS'] = T(L['format']['focus_late'], lang)
    # ACTION
    blocks['ACTION'] = action_text(sc, b, V, face)
    # MOVE, each move or turn that happens in this shot, with its seconds and both ends
    if sc.blk:
        # each mover's screen direction from this set-up, kept from the shot before or turned round
        # and said so, where a mover is when the shot opens mid-move, and that the move goes on past the cut
        pv = sc.beats_all[b.i - 1] if b.i > 0 and b.i - 1 < len(sc.beats_all) else None
        prev_v = (pv.setup, pv.ts, pv.te) if pv is not None and pv.setup in sc.blk.setups else None
        own = b.setup if (b.setup in sc.blk.setups and A['class'] not in ('pov', 'insert')) else None
        mv = sc.blk.move_lines(b.ts, b.te, own, prev_v)
        ft = b.get('face_to')
        fw_ = b.get('fwho') or b.who
        if ft and fw_ in sc.blk.tags:
            # a turn of the subject in this shot toward someone or something else than the one they face is
            # not printed (one facing per person per shot)
            rx_t = re.compile(re.escape(fw_) + r'(?![A-Za-z0-9_])\s?(?:turns to face|转身面向)\s?([^.,;。，；]+)')
            mv = [ln for ln in mv if not (rx_t.search(ln) and not rx_t.search(ln).group(1).strip().startswith(ft))]
        if mv:
            blocks['MOVE'] = '\n'.join(mv)
    # a wordless shot carries the place's live sound, so no stretch of the clip is left to a score
    bed = sound_bed(sc, b)
    if bed:
        blocks['SOUND'] = bed
    # the order of the lines inside a SHOT is data (EN: ACTION first, untested; ZH: unchanged, it rendered)
    order = list(L['format']['shot_order'][lang])
    order.insert(order.index('ACTION') + 1, 'MOVE')
    # the sound bed closes the EN shot (ACTION first); in ZH it stands before ACTION, which stays last (rendered order)
    order.insert(order.index('ACTION') if order[-2:] == ['ACTION', 'MOVE'] else len(order), 'SOUND')
    return '\n'.join(blocks[k] for k in order if blocks.get(k))


# the angles whose own words name the view of the frame's subject ('face', 'side', 'back');
# WHERE does not say that view again (one home per fact; "from behind … the back of the head" next to "face to the frame")
VIEW_NAMED = {'ots': 'face', 'along_arm': 'face', 'three_quarter': 'face', 'deep_34': 'face', 'frontal': 'face',
              'into_lens': 'face', 'depth_two': 'face', 'glass': 'face', 'reflection': 'face', 'profile': 'side',
              'two_profile': 'side', 'walk_side': 'side', 'lost_profile': 'back'}


def place_ambience(sc):
    """The place's live sound (bible place `sound`, else the default), with the weather's own sound when the place
    does not name it already (as SOUND in the tail)."""
    L = lib()
    lang = sc.lang
    A = L['audio']
    # 2.2.0: the spec's own `sound` replaces the place's for this clip ("the only music is the piano")
    amb = sc.T(sc.spec.get('sound')) or sc.T(sc.place.get('sound')) or T(A['ambience_default'], lang)
    if sc.weather:
        ws = L['weather']['kinds'].get(sc.weather.get('kind'), {}).get('sound')
        if ws and not name_words(T(ws, lang)) <= name_words(amb):
            amb += ('; ' if lang == 'en' else '；') + T(ws, lang)
    return amb.rstrip('.。')


def sound_bed(sc, b):
    """the SOUND line of a shot with no spoken line: the place's live sound, the beat's own `sfx`,
    carried across the cut; the last shot holds it to the last frame (the emotional ending above all)."""
    if b.lines or sc.mode != 'scene' or 'F-SOUND' in sc.keep:
        return ''
    S = lib()['w402']['sound']
    lang = sc.lang
    sfx = sc.T(b.get('sfx')).rstrip('.。') if b.get('sfx') else ''
    last = b.i == len(sc.beats_all or sc.beats or []) - 1
    return fill(T(S['bed_last' if last else 'bed'], lang), place=sc.T(sc.place.get('name')) or sc.T(sc.place.get('card')) or '-',
                ambience=place_ambience(sc), sfx=fill(T(S['sfx'], lang), sfx=sfx) if sfx else '')


def su_of(sc, b):
    return sc.setups.get(b.setup, {}) if b.setup else {}


def where_text(sc, b, A, row=0):
    """The WHERE clause of a shot (Blocking.where_clause): who is sharp, soft or out of frame comes from the angle class
    and the size; the opener names everyone present left to right. row=1/2: the SHOT LIST forms."""
    blk = sc.blk
    if not blk or b.setup not in blk.setups:
        return ''
    hf = shot_hfov(sc, b)
    cls = A.get('class')
    if row and (cls == 'insert' or b.size == 'insert'):
        # an insert's row names its thing and whose hand holds it (never an empty WHERE)
        th = b.thing or ''
        if not th:
            return ''
        hw = insert_holder(sc, b)
        V4 = lib()['v401']
        return fill(T(V4['row_insert'] if hw else V4['row_insert_free'], sc.lang), thing=th, who=sc.label(hw) if hw else '')
    bd, ss, hf = where_inputs(sc, b, A)
    fw = blk_shot(sc, b)['who']
    if cls == 'pov' and b.angle != 'opener':
        # the camera is the viewer's own eyes: WHERE names the viewer's place and what the eyes rest on
        vw = fw
        if vw not in blk.tags:
            return ''
        st = blk.at(vw, blk.where_t(vw, bd))
        if not st['present']:
            return ''
        tgt = b.get('pov') or (None, None)
        own = fill(T(lib()['v40_int']['pov_setup'], sc.lang), who=sc.label(vw))
        loc = blk._loc(st['xy'], st['spot'])
        setup = own + ((('，' if sc.lang == 'zh' else ', ') + ('在' if sc.lang == 'zh' and loc else '') + loc) if loc else '')
        if tgt[0] == 'person' and tgt[1] in blk.tags:
            so = blk.at(tgt[1], blk.where_t(tgt[1], bd))
            item = tgt[1] + ((' ' if sc.lang == 'en' else '') + blk._loc(so['xy'], so['spot']) if so['present'] and not row else '')
        else:
            item = tgt[1] or ''
        if row:
            return blk._tidy(fill(BK.lib()['words']['where_row'][sc.lang], items=own + (' → ' + item if item else '')))
        return blk._tidy(fill(BK.lib()['words']['where'][sc.lang], setup=setup, items=item))
    if b.centre:
        # the subject of a shot centred on request stands on the frame's middle line in WHERE too
        bd = dict(bd, centre=centre_words('where', sc.lang), centre_row=centre_words('row', sc.lang))
    return blk.where_clause(bd, b.setup, b.size, hf, ss, row=row)


def where_inputs(sc, b, A):
    """(the blocking beat, the sharp/soft wish per person, the field) WHERE and shot_modes both read: the
    opener names everyone sharp with no subject; otherwise the angle class and the size say who is wished sharp, soft or
    out (the blocking module then puts anyone outside the field out)."""
    blk = sc.blk
    hf = shot_hfov(sc, b)
    cls = A.get('class')
    bd = dict(blk_shot(sc, b))
    if b.get('third') in ('left', 'right') and not b.get('centre') and geometry_on(sc):
        bd['third'] = b.third       # 2.3.0: the frame is aimed for the shot's own third (B-THIRD may have turned it)
    pres = [p for p in blk.present(b.ts, max(b.te, b.ts + 0.01))]
    ss = {}
    fw = bd['who']
    if b.angle == 'opener':
        bd['who'] = None            # everyone left to right, each sharp with their place
        bd['_nb'] = True
        bd['opener'] = True         # the people who come in stand at their entry mark
        ss = {p: 'sharp' for p in pres}
    elif cls != 'pov':
        if b.angle in VIEW_NAMED:
            bd['view_named'] = VIEW_NAMED[b.angle]      # FRAME names the subject's view; WHERE leaves it to FRAME
        for p in pres:
            if p == fw:
                continue
            if cls in ('two', 'side') or b.size in ('full', 'wide'):
                ss[p] = 'sharp'
            elif cls in ('shoulder', 'depth') and p == bd['partner']:
                ss[p] = 'soft'
            elif b.size in ('close', 'tight', 'insert'):
                ss[p] = 'out'
            else:
                ss[p] = 'soft'
        if cls not in ('insert', 'depth', 'shoulder'):
            # a person who speaks a line in this shot is sharp in it (never a soft shape at the
            # edge with a moving mouth); the plan still puts them out when they stand outside the field
            for p in seen_need(sc, b):
                if p in pres and p != fw:
                    ss[p] = 'sharp'
    return bd, ss, hf


def shot_modes(sc, b, A=None):
    """who the frame of shot b holds, from the one presence source (Blocking.frame_modes, the
    same call WHERE makes): {tag: 'subject'|'sharp'|'soft'|'out'|'hidden'} for everyone present in the shot's window. A
    POV holds the person it looks at; an insert holds the hand that works its thing. None without a plan or a set-up."""
    blk = sc.blk
    if not blk or b.setup not in blk.setups or b.ts is None:
        return None
    if A is None:
        A = dict(lib()['angles'], **lib()['angles_forced']).get(b.angle) or {}
    cls = A.get('class')
    pres = [p for p in blk.present(b.ts, max(b.te, b.ts + 0.01))]
    if cls == 'insert' or b.size == 'insert':
        hw = b.insert_hand if (b.insert_hand and b.insert_hand in pres) else None
        return {p: ('subject' if p == hw else 'out') for p in pres}
    if cls == 'pov':
        pt = b.get('pov') or pov_target(sc, b) or (None, None)
        tgt = pt[1] if pt[0] == 'person' else None
        return {p: ('sharp' if p == tgt else 'out') for p in pres}
    key = (b.i, b.setup, b.angle, b.size, b.view, float(b.ts), float(b.te), frame_pair(sc, b, b.angle), b.get('third'))
    memo = sc.__dict__.setdefault('_modes', {})
    if key not in memo:
        bd, ss, hf = where_inputs(sc, b, A)
        memo[key] = blk.frame_modes(bd, b.setup, hf, ss)
    return dict(memo[key])


def geo_frame(sc, b):
    """2.3.0: the shot's own frame by geometry (Blocking.frame_geo: the set-up's position, the face on its third, the
    size's field at the face's distance, each person projected at the height of their posture), or None without a plan,
    a set-up or a person to frame."""
    blk = sc.blk
    if not blk or b.setup not in blk.setups or b.ts is None or b.angle in ('opener', 'pov') or b.size in ('insert',) or \
            not geometry_on(sc):
        return None
    fw = b.get('fwho') or b.who
    if fw not in blk.tags:
        return None
    key = (b.i, b.setup, b.angle, b.size, b.view, float(b.ts), float(b.te), fw, b.get('third'), bool(b.get('centre')))
    memo = sc.__dict__.setdefault('_geo', {})
    if key not in memo:
        bd = dict(blk_shot(sc, b))
        bd['do'] = b.get('do')      # the people the shot's own action names are in it
        memo[key] = blk.frame_geo(bd, b.setup, b.size, None if b.get('centre') else b.get('third'), shot_hfov(sc, b))
    return memo[key]


def geo_in(sc, b, tag):
    """2.3.0: True / False when the geometry knows whether tag is inside shot b's frame, None when it does not."""
    g = geo_frame(sc, b)
    if not g or tag not in g['people']:
        return None
    return bool(g['people'][tag]['in'])


def geo_side(sc, b, tag):
    """2.3.0: the side of shot b's own frame tag shows on, left or right of the face it frames, where the geometry
    has them inside it; else screen_side."""
    g = geo_frame(sc, b)
    v = (g or {}).get('people', {}).get(tag)
    sv = (g or {}).get('people', {}).get(g['subj']) if g and g.get('subj') else None
    if v and v.get('in') and v.get('nx') is not None and sv and sv.get('nx') is not None and tag != g['subj']:
        return 'left' if v['nx'] < sv['nx'] else 'right'
    return screen_side(sc, b, tag)


def screen_side(sc, b, tag):
    """the side of the frame tag shows on, left or right of the subject (as WHERE writes a soft edge); None
    without a plan, a set-up, a subject or that person in the place."""
    blk = sc.blk
    if not blk or b.setup not in blk.setups or tag not in blk.tags:
        return None
    bd = blk_shot(sc, b)
    subj = bd['who']
    if not subj or subj not in blk.tags or subj == tag:
        return None
    su = blk.setups[b.setup]
    ss_, st = blk.at(subj, blk.where_t(subj, bd)), blk.at(tag, blk.where_t(tag, bd))
    if not ss_['present'] or not st['present']:
        return None
    return 'left' if blk._rel(su, st['xy']) < blk._rel(su, ss_['xy']) else 'right'


def in_frame(sc, b, tag, A=None):
    """tag is seen in shot b's frame (the subject, sharp or soft at an edge), by the one presence source;
    a tag the plan does not place (a far figure, a thing) answers None."""
    m = shot_modes(sc, b, A)
    if m is None or tag not in (sc.blk.tags if sc.blk else ()):
        return None
    return m.get(tag) in ('subject', 'sharp', 'soft')


def seen_clauses(sc, b, A):
    """FRAME clauses: a prop's true size in an insert or a close view. 3.5.4: F-SEEN writes nothing into the
    frame (the hands, the looked-at thing and the last image are CHECKs only)."""
    out = ''
    key = b.thing_key
    if key and (A['class'] == 'insert' or b.size in ('insert', 'close', 'tight')):
        out += scale_clause(sc, key, b)
    return out


def scale_clause(sc, key, b):
    """a prop keeps its true size in an insert or a close view: its `scale`, else, for a thin
    thing, the thickness of the other shots and a NOTE."""
    th = sc.things.get(key) or {}
    pv = sc.props.get(key) if isinstance(sc.props.get(key), dict) else {}
    F = lib()['v353']['scale']
    lab = sc.label(key)
    scale = pv.get('scale') or th.get('scale')
    if scale:
        return fill(T(F['frame'], sc.lang), thing=lab, scale=sc.T(scale).rstrip('.。'))
    blob = key + ' ' + ' '.join(canon(th.get(k)) for k in ('name', 'tag'))
    blobz = ' '.join(T(th.get(k), 'zh') for k in ('name', 'tag') if isinstance(th.get(k), dict))
    if RX['thin_en'].search(blob) or RX['thin_zh'].search(re.sub(r'铰链|拉链|项链|链接', '', blobz)):
        if key not in sc.scale_asked:
            sc.scale_asked.add(key)
            sc.tips.append('shot %d: %s in a close view has no scale; give the thing a `scale` ("as thick as a finger"); the '
                           'frame keeps the thickness of the other shots (without it a rope turns into a hawser in the insert).'
                           % (b.i + 1, T(th.get('name') or key, 'en')))
        return fill(T(F['same'], sc.lang), thing=lab)
    return ''


def is_exterior(sc):
    pl = sc.place
    if pl.get('exterior') is not None:
        return bool(pl.get('exterior'))
    S = lib()['v353']['sky']
    key = ((pl.get('light') or {}).get('key') or {}) if isinstance(pl.get('light'), dict) else {}
    if key.get('type') in S['exterior_keys'] or isinstance(pl.get('sun'), dict) or pl.get('sky'):
        return True
    blob = canon(pl.get('name')) + ' ' + T(pl.get('name'), 'zh')
    return bool(RX['ext'].search(blob))


def card_hour(sc):
    h = sc.place.get('hour') or sc.spec.get('hour') or 'day'
    return h if h in lib()['v353']['sky']['hour'] else 'day'


def hour_sky_line(sc):
    """every exterior shot names the card's hour and its sky."""
    if not is_exterior(sc):
        return ''
    S = lib()['v353']['sky']
    lang = sc.lang
    h = card_hour(sc)
    return fill(T(S['line'], lang), hour=T(S['hour'][h], lang), sky=sky_words(sc))


def phrase_safe(v):
    """a bible free-text phrase that fills a slot inside one sentence (the sky, a light's phrase) keeps that
    sentence whole: its own ';' / '；' become commas and its end stop goes ({"en", "zh"} or a string)."""
    def one(x):
        if not isinstance(x, str):
            return x
        x = x.strip().rstrip('.。;；')
        return re.sub(r'\s*;\s*', ', ', x).replace('；', '，')
    if isinstance(v, dict):
        return {k: (one(x) if k in ('en', 'zh') else x) for k, x in v.items()}
    return one(v)


def sky_words(sc):
    S = lib()['v353']['sky']
    lang = sc.lang
    if sc.place.get('sky'):
        return sc.T(phrase_safe(sc.place['sky']))
    h = card_hour(sc)
    colour = ''
    if sc.newlight:
        k = sc.place['light']['key']
        colour = _tx(k.get('colour'), lang) or _tx(lib()['light_gen']['sources'][k['type']]['colour'], lang)
    elif isinstance(sc.place.get('sun'), dict):
        colour = sc.T(sc.place['sun'].get('colour'))
    colour = colour or ('warm gold' if lang == 'en' else '暖金色')
    colour = re.sub(r',? about [\d,.\- ]+K.*$', '', colour)
    return fill(T(S['default'][h], lang), colour=colour)


# ---------------------------------------------------------------- the light generator
# A port of lightgen from LIGHT35's reference implementation: the place's key in the card's
# frame of degrees, the set-up's facing, the angle and the size give the five slots of the
# LIGHT line: the source in frame, the edge, the face with its fill, the background dissolving
# into light, one accent. The data is lib40.json light_gen; tests/light_examples.json checks it.

def wrap180(a):
    return (a + 180.0) % 360.0 - 180.0


def lg_rel_class(rel):
    r = abs(rel)
    for c in lib()['light_gen']['geometry']['classes']:
        if r <= c['max_abs_rel']:
            return c['id']
    return 'behind_cam'


def lg_class(table, item, default):
    for k, v in table.items():
        if isinstance(v, list) and item in v:
            return k
    return default


def _tx(d, lang):
    if d is None:
        return ''
    if isinstance(d, dict):
        return d.get(lang) or d.get('en') or ''
    return d


def _fmt(s, **kw):
    out = s
    for k, v in kw.items():
        out = out.replace('{' + k + '}', v)
    return out


def setup_rel(place, setup):
    key = (place.get('light') or {}).get('key') or {}
    if 'key_rel' in setup:
        kr = setup['key_rel']
        words = lib()['light_gen']['geometry']['key_words']
        if isinstance(kr, str):
            kr = words.get(kr, 0)
        if isinstance(kr, (int, float)):
            return float(kr)
    return wrap180(float(key.get('az', 0)) - float(setup.get('facing', 0)))


def tint_fn(st, key, lang):
    """a lamp or a street lamp takes its colour from the bible or the card: the source's own colour words
    (its `tint`) give way to the key's colour; the generator is otherwise unchanged."""
    kc = _tx(key.get('colour'), lang)
    dc = _tx(st.get('colour'), lang)
    pairs = (st.get('tint') or {}).get(lang) or []
    if not kc or kc == dc or not pairs:
        return lambda x: x

    def f(x):
        if not x:
            return x
        for pat, rep in pairs:
            x = re.sub(pat, rep.replace('{c}', kc), x)
        if lang == 'en':
            x = re.sub(r'\ba (?=[aeiouAEIOU])', 'an ', x)
            x = re.sub(r'\ban (?=[^aeiouAEIOU\s])', 'a ', x)
        return x
    return f


def kelvin_ok(st, key):
    """The source's kelvin is printed only for its own colour: never a hard-coded 2,000 K against the card's colour."""
    kc = _tx(key.get('colour'), 'en')
    return st.get('kelvin') and (not kc or kc == _tx(st.get('colour'), 'en'))


# ---------------------------------------------------------------- 4.0.2: the light only from the card

_RX402 = {}


def _rx402(p, flags=0):
    """A pattern of this package compiled once and kept here: a build already sends about 510 distinct patterns through
    the re module's own cache of 512, and every pattern over that recompiles all of them (0.09 s builds became 0.3 s)."""
    k = (p, flags)
    r = _RX402.get(k)
    if r is None:
        r = _RX402[k] = re.compile(p, flags)
    return r


def _has_words(phrase, text):
    """phrase occurs in text as whole words (no letter on either side), without a regex."""
    if not phrase:
        return False
    i = text.find(phrase)
    while i >= 0:
        a = text[i - 1] if i > 0 else ' '
        b = text[i + len(phrase)] if i + len(phrase) < len(text) else ' '
        if not ('a' <= a <= 'z') and not ('a' <= b <= 'z'):
            return True
        i = text.find(phrase, i + 1)
    return False

def light_second(LT, lang):
    """the second source only from the bible's `light.second`:
    (phrase, type), or ('', None) when the bible gives none. 3.5.6 added one per key type (a window-only kitchen got "the
    warm spill of the nearest lamp", a candle at 1 a.m. "the cool daylight from the window")."""
    s2 = LT.get('second') if isinstance(LT, dict) and isinstance(LT.get('second'), dict) else None
    if not s2:
        return '', None
    SE = lib()['light_gen']['seconds']
    typ = s2.get('type') if s2.get('type') in SE else None
    phrase = _tx(phrase_safe(s2.get('phrase')), lang) or (_tx(SE[typ]['phrase'], lang) if typ else '')
    return phrase, typ


def light_bounce(LT, lang):
    """The key's own bounce off the bible's first bounce surface (the bounce template), else off the nearest lit surface."""
    BO = lib()['light_gen']['bounces']
    bnc = ((LT.get('bounce') if isinstance(LT, dict) else None) or [None])[0]
    if isinstance(bnc, dict) and bnc.get('what'):
        carry = _tx(BO['carry'].get(bnc.get('material', 'default'), BO['carry']['default']), lang)
        return _fmt(_tx(BO['template'], lang), carry=carry, what=_tx(bnc['what'], lang))
    return _fmt(_tx(BO['template'], lang), carry=_tx(BO['carry']['default'], lang), what=_tx(BO['default_what'], lang))


def light_shade(LT, key_type, lang):
    """the colour of the shadow side. The colour words of the bible's second
    source when they are of one kind (blue, warm or cool); else its type's own shade (a bounce type such as white_wall
    takes the key's); else the key's own warm or cool bounce."""
    G = lib()['light_gen']
    SH = G['shade']
    V = lib()['v402l']['second']
    keyc = SH['warm'] if key_type in SH['warm_keys'] else SH['cool']
    s2 = LT.get('second') if isinstance(LT, dict) and isinstance(LT.get('second'), dict) else None
    if not s2:
        return _tx(keyc, lang)
    words = canon(s2.get('phrase')).lower()
    warm = _rx402(V['warm_rx_en']).search(words)
    blue = _rx402(V['blue_rx_en']).search(words)
    cool = _rx402(V['cool_rx_en']).search(words)
    if blue and not warm:
        return _tx(V['blue'], lang)
    if warm and not (cool or blue):
        return _tx(SH['warm'], lang)
    if cool and not warm:
        return _tx(SH['cool'], lang)
    typ = s2.get('type')
    sec = G['seconds'].get(typ) if typ else None
    if sec and typ not in V['own_bounce_types']:
        return _tx(sec['shade'], lang)
    return _tx(keyc, lang)


def card_light(sc):
    """the card's light as the generator reads it: the bible's `light`, and, for
    an exterior lit by the sun at day, dawn or dusk with no `light.second`, the card's own sky (the bible's `sky` words) as
    the second source of the shadow sides: the sky is on the card. Nothing else is ever added. Cached per scene."""
    if getattr(sc, '_card_light', None) is not None:
        return sc._card_light
    LT = sc.place.get('light') if isinstance(sc.place.get('light'), dict) else {}
    out = LT
    V = lib()['v402l']['second']
    key = LT.get('key') if isinstance(LT.get('key'), dict) else {}
    h = card_hour(sc)
    if LT and not isinstance(LT.get('second'), dict) and key.get('type') in V['sky_keys'] and h in V['sky_hours'] and \
            sc.place.get('sky') and is_exterior(sc):
        out = dict(LT, second={'type': V['sky_hours'][h], 'phrase': phrase_safe(sc.place['sky']), 'card_sky': True})
    sc._card_light = out
    return out


def key_mark(sc):
    """where the practical key light stands in the plan: {'mark': key} or {'xy': (x, y)}, or None
    (a sky type, no plan, no sure match). The bible key's `at` (a mark key or [x, y]) wins; else the mark named by the head
    of the key's own words ("the neon cocktail glass" of "the neon cocktail glass on its bracket"), read in English so the
    EN and ZH builds agree. Cached per scene."""
    if getattr(sc, '_key_mark', None) is not None:
        return sc._key_mark or None      # False: computed, no mark
    sc._key_mark = False
    blk = sc.blk
    LT = sc.place.get('light') if isinstance(sc.place.get('light'), dict) else {}
    key = LT.get('key') if isinstance(LT.get('key'), dict) else {}
    P = lib()['v402l']['practical']
    if not blk or not getattr(blk, 'marks', None) or not key or key.get('type') in P['sky_types']:
        return None
    at = key.get('at')
    if isinstance(at, str) and at in blk.marks:
        sc._key_mark = {'mark': at}
        return sc._key_mark
    if isinstance(at, (list, tuple)) and len(at) == 2 and all(isinstance(v, (int, float)) for v in at):
        sc._key_mark = {'xy': (float(at[0]), float(at[1]))}
        return sc._key_mark
    what = canon(key.get('what') or key.get('src') or '').lower()
    head = _rx402(P['head_stop_en']).split(' ' + what + ' ')[0].strip()
    head = _rx402(r"^(?:the|a|an|one|two|three)\s+").sub('', head)
    if len(head) < 3:
        return None
    hw = head.split()
    tail = ' '.join(hw[-2:]) if len(hw) >= 2 else head

    has = _has_words
    cands = []
    for k, m in blk.marks.items():
        name = (m.get('en') or '').lower()
        core = blk._core(m.get('en') or '')
        mhead = _rx402(P['head_stop_en']).split(' ' + name + ' ')[0].strip().split()
        if len(core) >= 3 and has(core, head):
            cands.append((0, -len(core), k))
        elif has(head, name):
            cands.append((1, -len(head), k))
        elif has(tail, name):
            cands.append((2, -len(tail), k))
        elif mhead and len(hw[-1]) >= 3 and hw[-1] in (mhead[-1], k.lower()):
            cands.append((3, 0, k))     # the same head noun: "the pitch torch" and "the torch in its iron bracket"
    if not cands:
        return None
    cands.sort()
    if len(cands) > 1 and cands[0][:2] == cands[1][:2]:
        return None
    sc._key_mark = {'mark': cands[0][2]}
    return sc._key_mark


def practical_light(sc, b):
    """for a practical key the plan places,
    the light's bearing from the frame's own subject relative to the set-up's look (rel, as setup_rel), the source as the
    set-up sees it (vis: 'ok' in the field, 'out', 'behind' the lens, 'camera' at its own spot) and whether an overhead
    source hangs close above the subject. None: no practical, no subject in the place, or the source right at the subject."""
    km = key_mark(sc)
    blk = sc.blk
    if not km or b.setup not in blk.setups:
        return None
    fw = b.get('fwho') or b.who
    if fw not in blk.tags:
        return None
    t = blk_mid(sc, b, fw)
    st = blk.at(fw, t)
    if not st['present'] or not st['xy']:
        return None
    P = lib()['v402l']['practical']
    su = blk.setups[b.setup]
    hf = shot_hfov(sc, b)
    if 'mark' in km:
        src = blk._near_pt(blk.marks[km['mark']], st['xy'])
        vis = blk._mark_visible(km['mark'], b.setup, hf)
    else:
        src = km['xy']
        if BK.dist(src, su['at']) < blk.cam_spot:
            vis = 'camera'
        else:
            r = blk._rel(su, src)
            vis = 'behind' if abs(r) >= 90 else ('ok' if abs(r) <= hf / 2.0 + 5.0 else 'out')
    hd = BK.dist(src, st['xy'])
    if hd < P['min_m']:
        return None
    LT = sc.place.get('light') or {}
    key = LT.get('key') or {}
    el = key.get('el') or lib()['light_gen']['sources'].get(key.get('type'), {}).get('el')
    rel = wrap180(BK.bearing(BK.sub(src, st['xy'])) - su['facing'])
    names = []
    if 'mark' in km:
        m = blk.marks[km['mark']]
        zh = m.get('zh') or ''
        names = [blk._core(m.get('en') or ''), zh[1:] if zh.startswith('在') else zh]
    return {'rel': rel, 'vis': vis, 'overhead': el == 'overhead' and hd < P['overhead_m'], 'names': [n for n in names if len(n) >= 2]}


def place_wet(sc):
    """(wet skin, wet surfaces): rain or snow weather, a rain, spray or steam air on the card; wet surfaces also with a wet
    or water bounce."""
    V = lib()['v402l']['look']
    LT = sc.place.get('light') if isinstance(sc.place.get('light'), dict) else {}
    air = (LT.get('air') or {}).get('kind') if isinstance(LT.get('air'), dict) else None
    wk = (sc.weather or {}).get('kind') if isinstance(sc.weather, dict) else None
    skin = wk in V['wet_weather'] or air in V['wet_air']
    surf = skin or any(isinstance(x, dict) and x.get('material') in V['wet_bounce'] for x in (LT.get('bounce') or []))
    return skin, surf


def lightgen(place, shot, lang='en'):
    G = lib()['light_gen']
    GEO, S = G['geometry'], G['sources']
    L = place['light']
    key = L['key']
    st = S[key['type']]
    rep = []
    who = shot.get('who', '')
    sc = lg_class(GEO['size_classes'], shot['size'], 'medium')
    ac = lg_class(GEO['angle_classes'], shot.get('angle', 'three_quarter'), 'toward')
    setup = place['setups'][shot['setup']]
    # a practical key the plan places is read from the subject's own position (shot['rel'])
    rel = float(shot['rel']) if shot.get('rel') is not None else setup_rel(place, setup)
    rc = lg_rel_class(rel)
    if shot.get('no_sun_ahead') and str(key.get('type') or '').startswith('sun') and rc in ('ahead', 'ahead_side'):
        rc = 'side'     # 2.4.0: no sun in frame and no against-the-sun look: the sun lights from beyond the frame edge
    side_k = 'neg' if rel < 0 else 'pos'
    other_k = 'pos' if side_k == 'neg' else 'neg'
    third = shot.get('third', 'L')
    open_k = 'pos' if third == 'L' else 'neg'
    sidew = _tx(GEO['side_words'][side_k], lang)
    otherw = _tx(GEO['side_words'][other_k], lang)
    openw = _tx(GEO['side_words'][open_k], lang)
    el = key.get('el') or st['el']
    vertical = shot.get('aspect') == '9:16'
    srcn = _tx(key.get('what'), lang) or _tx(st['name'], lang)
    colour = _tx(key.get('colour'), lang) or _tx(st['colour'], lang)
    base = dict(src=srcn, who=who, side=sidew, other=otherw, open=openw, colour=colour)
    tinted = tint_fn(st, key, lang)
    recipe = rc
    if sc in ('close', 'medium') and el == 'overhead' and (rc != 'behind_cam' or shot.get('overhead')):
        recipe = 'top'
    if shot.get('overhead') and sc == 'wide':
        recipe = 'top'      # a practical hanging close above the subject lights from above in a wide view too
    if sc in ('close', 'medium') and el == 'below':
        recipe = 'under'
    if rc == 'ahead' and el in ('high', 'overhead') and recipe not in ('top', 'under'):
        recipe = 'ahead_high'
    override = None
    if sc in ('close', 'medium'):
        if ac == 'away' and rc in ('ahead', 'ahead_side'):
            override = 'away'
        elif ac == 'profile' and rc == 'ahead':
            override = 'profile_toward'
        elif ac == 'profile' and rc == 'ahead_side' and side_k != open_k:
            override = 'profile_behind'
        elif ac == 'up' and rc in ('ahead', 'ahead_side'):
            override = 'up'
    if ac == 'down':
        override = 'down'
    LN = G['lines']
    V4 = lib()['v402l']
    vis = shot.get('src_vis')
    if vis and vis != 'ok' and override in ('away', 'profile_toward', 'up'):
        override = None     # these open "In frame" on the source; a practical outside this field is not in frame
    if vis and vis != 'ok' and not override and sc != 'insert' and recipe in ('ahead', 'ahead_high'):
        recipe = 'ahead_side'     # the source beyond the subject but outside this field: at the edge, not "in frame"
    if sc == 'insert':
        tmpl = LN['insert']['ahead' if rc == 'ahead' else 'any']
    elif override:
        tmpl = LN['angle_overrides'][override]
    elif vis == 'ok' and recipe in ('behind_cam', 'front_side'):
        tmpl = V4['lines_fg'][sc][recipe]
    else:
        tmpl = LN[sc][recipe]
    tmpl = _tx(tmpl, lang)
    W = G['where']
    if override == 'up':
        where = _tx(W['up'], lang)
    elif vertical:
        where = _tx(W['v']['close' if sc == 'close' else ('medium' if sc == 'medium' else 'wide')], lang)
    else:
        elk = 'high' if el in ('high', 'overhead') else ('low' if el == 'low' else 'level')
        szk = 'close' if sc == 'close' else ('medium' if sc in ('medium', 'insert') else 'wide')
        tab = W['h'][elk]
        where = _tx(tab.get(szk) or tab.get('medium'), lang)
        if abs(rel) > 8 and rc == 'ahead':
            where = where.replace('{open}', '{side}')
    where = _fmt(where, **base)
    gen = G['generic']
    src_frame = _fmt(tinted(_tx(st['in_frame'], lang)), where=where, **base)
    src_edge = _fmt(tinted(_tx(st['at_edge'], lang)), **base)
    src_off = _fmt(tinted(_tx(st['off_side'], lang)), **base)
    if vis == 'ok':
        src_off = src_edge          # a practical the set-up sees is at the frame edge, not beyond it
    elif vis:
        src_edge = src_off          # a practical outside this field is beyond the edge
    src_above = _fmt(tinted(_tx(st['above'], lang)), **base)
    src_top = _fmt(tinted(_tx(st.get('top') or gen['top'], lang)), **base)
    src_under = _fmt(tinted(_tx(st.get('under') or gen['under'], lang)), **base)
    rim = _fmt(tinted(_tx(st['rim'], lang)), **base)
    rp = ''
    RP = G['rim_parts']
    if sc in RP and isinstance(RP[sc], dict):
        rp = _fmt(_tx(RP[sc].get('ahead_side' if rc == 'ahead_side' else 'ahead'), lang), **base)
    SE, BO, SH = G['seconds'], G['bounces'], G['shade']
    # the second source only from the bible; without one the shadow side takes the key's own bounce
    sec_phrase, sec_k = light_second(L, lang)
    fill_parts = []
    if sec_phrase:
        fill_parts.append(sec_phrase)
    bnc = (L.get('bounce') or [None])[0]
    if bnc:
        carry = _tx(BO['carry'].get(bnc.get('material', 'default'), BO['carry']['default']), lang)
        fill_parts.append(_fmt(_tx(BO['template'], lang), carry=carry, what=_tx(bnc['what'], lang)))
    if not fill_parts:
        fill_parts.append(_fmt(_tx(BO['template'], lang), carry=_tx(BO['carry']['default'], lang), what=_tx(BO['default_what'], lang)))
    # a part that has its own 和 is joined with 、 (never "A和B和C")
    fill_ = (' and ' if lang == 'en' else ('、' if any('和' in x for x in fill_parts) else '和')).join(fill_parts)
    reg = SH['beat_override'].get(shot.get('beat', ''), SH['register_map'].get(shot.get('register', 'drama'), 'drama'))
    shade_c = light_shade(L, key['type'], lang)      # the shade colour from the card's own words
    sh = SH['by_register'][reg]
    shade = _fmt(sh[lang], c=shade_c)
    lift = _fmt(_tx(SH['lift'], lang), fill=fill_) if sh['lift'] else ''
    AI_ = G['air']
    air = ''
    ak = (L.get('air') or {}).get('kind')
    if ak == 'breath' and not place.get('cold'):
        ak = None     # breath vapour only in the cold
    if ak and rc in ('ahead', 'ahead_side', 'side') and sc != 'insert':
        air = _fmt(_tx(AI_['kinds'][ak], lang), beam=_tx(st['beam'], lang), src=srcn, colour=colour) + _tx(AI_['tail'], lang)
    DI = G['dissolve']
    view = str(shot.get('view', '29'))
    bg = _tx(setup.get('behind'), lang)
    # the bokeh names lamplight (灯光) only where a lamp, a fire or a sign is in the background, bright
    # points (亮处) where another light is or the view looks toward the key, and soft shapes where nothing is lit; read in
    # both languages so the EN and ZH builds agree (a grey wall at dawn had "里面的灯光" where nothing burns)
    V4D = V4['dissolve']
    bg_src = [setup.get('behind')] if bg else []
    if bg and vis == 'ok' and recipe in ('behind_cam', 'front_side') and \
            any(n and n.lower() in (canon(setup.get('behind')).lower() + ' ' + _tx(setup.get('behind'), 'zh')) for n in shot.get('src_names') or []):
        bg, bg_src = '', []     # the practical stands between the lens and the subject, not behind the subject
    lamp_key = key['type'] not in V4['practical']['sky_types'] and key['type'] not in ('skylight',)
    bg_kind = None
    if not bg:
        glows = [g for g in L.get('glows', []) if abs(wrap180(float(g['az']) - float(setup.get('facing', 0)))) <= 40]
        if shot.get('src_names') and rc not in ('ahead', 'ahead_side'):
            # the practical key is behind the subject only when this view looks toward it
            glows = [g for g in glows if not any(n.lower() in (canon(g.get('what')).lower() + ' ' + _tx(g.get('what'), 'zh'))
                                                 for n in shot['src_names'])]
        if glows:
            bg = (', ' if lang == 'en' else '、').join(_tx(g['what'], lang) for g in glows)
            bg_src = [g.get('what') for g in glows]
            bg_kind = 'bright'          # a glow is a light; a lamp only when its words say so
        elif rc in ('ahead', 'ahead_side'):
            bg = _fmt(_tx(DI['lit_air'], lang), src=srcn)
            bg_kind = 'lamp' if lamp_key else 'bright'
        else:
            bg = _tx(key.get('lands'), lang) or _fmt(tinted(_tx(st['lands'], lang)), **base)
            rep.append('F-LIGHT-NOGLOW')
            bg_kind = 'lamp' if lamp_key else 'bright'
    b_en = ' '.join(canon(x) for x in bg_src)
    b_zh = ' '.join(_tx(x, 'zh') if isinstance(x, dict) else '' for x in bg_src)
    if _rx402(V4D['lamp_rx_en'], re.I).search(b_en) or _rx402(V4D['lamp_rx_zh']).search(b_zh):
        bg_kind = 'lamp'
    elif bg_kind is None and (_rx402(V4D['lit_rx_en'], re.I).search(b_en) or _rx402(V4D['lit_rx_zh']).search(b_zh) or
                              (_rx402(V4D['soft_rx_en'], re.I).search(b_en) and not _rx402(V4D['dark_rx_en'], re.I).search(b_en)) or
                              (_rx402(V4D['soft_rx_zh']).search(b_zh) and not _rx402(V4D['dark_rx_zh']).search(b_zh))):
        bg_kind = 'bright'
    bgc = _tx(setup.get('behind_colour'), lang) or colour
    if bg_kind == 'lamp':
        BV = DI['by_view']
    elif bg_kind == 'bright' or rc in ('ahead', 'ahead_side'):
        BV = dict(DI['by_view'], **V4D['by_view_toward'])
    else:
        BV = V4D['by_view_unlit']
    dissolve = _fmt(_tx(BV.get(view, BV['29']), lang), c=bgc)
    behind = _fmt(_tx(DI['behind'], lang), bg=bg, dissolve=dissolve)
    AC = G['accent']
    acc_o = L.get('accent')
    if sc == 'close':
        # never a point of light in the eyes; the accent goes to a thing of the place in frame
        bmat = (bnc or {}).get('material')
        lands_c = _tx(key.get('lands'), lang) or _fmt(tinted(_tx(st['lands'], lang)), **base)
        if bnc and bmat in ('wet', 'water'):
            accent = _fmt(_tx(AC['doubling'], lang), what=_tx(bnc['what'], lang), src=srcn)
        elif any(p in tmpl for p in ('{src_frame}', '{src_edge}', '{src_above}', '{src_top}', '{src_under}')) and \
                shot.get('src_in_view', True):
            # the source as the brightest thing in the frame only when the plan puts it in this view
            accent = _fmt(tinted(_tx(st['close_accent'], lang)), **base)
        elif bg != lands_c:
            accent = lands_c
        else:
            accent = ''
    elif sc == 'medium':
        bmat = (bnc or {}).get('material')
        lands_c = _tx(key.get('lands'), lang) or _fmt(tinted(_tx(st['lands'], lang)), **base)
        if acc_o and shot.get('accent_in_view', True):
            accent = _fmt(_tx(AC['object'], lang), what=_tx(acc_o['what'], lang), colour=_tx(acc_o['colour'], lang))
        elif bnc and bmat in ('wet', 'water'):
            # a thing of the place, never sweat on the skin
            accent = _fmt(_tx(AC['doubling'], lang), what=_tx(bnc['what'], lang), src=srcn)
        elif bg != lands_c:
            accent = lands_c
        else:
            accent = ''
    else:
        bmat = (bnc or {}).get('material')
        if acc_o and acc_o.get('wide'):
            accent = _fmt(_tx(AC['object'], lang), what=_tx(acc_o['what'], lang), colour=_tx(acc_o['colour'], lang))
        elif bnc and bmat in ('wet', 'water'):
            accent = _fmt(_tx(AC['doubling'], lang), what=_tx(bnc['what'], lang), src=srcn)
        elif '{through}' not in tmpl:
            accent = _tx(L.get('through'), lang) or _fmt(tinted(_tx(st['through'], lang)), **base)
        else:
            accent = ''
    if lang == 'en' and accent:
        accent = accent[0].lower() + accent[1:]
    EX = G['exposure']
    exposure = ''
    if sc in ('close', 'medium') and recipe in ('ahead', 'ahead_side', 'ahead_high'):
        exposure = _tx(EX['ahead'], lang)
    elif sc == 'close' and recipe == 'side':
        exposure = _tx(EX['side'], lang)
    through = _tx(L.get('through'), lang) or _fmt(tinted(_tx(st['through'], lang)), **base)
    if lang == 'zh' and _tx(L.get('through'), lang) and not re.search(r'[亮光照透穿飘闪落映射泛浮升腾飞]', through):
        through += G['through_zh_tail']      # "；飞溅的浪花；" -> "；飞溅的浪花在光里发亮；"
    lands = _tx(key.get('lands'), lang) or _fmt(tinted(_tx(st['lands'], lang)), **base)
    shadow = _fmt(tinted(_tx(st['shadow'], lang)), **base)
    ground = _tx(place.get('ground'), lang) or ('the ground' if lang == 'en' else '地面')
    thing = _tx(shot.get('thing'), lang) or ('the thing in frame' if lang == 'en' else '画面里的东西')
    out = _fmt(tmpl, src_frame=src_frame, src_edge=src_edge, src_off=src_off, src_above=src_above, src_top=src_top,
               src_under=src_under, air=air, rim=rim, rim_parts=rp, shade=shade, lift=lift, behind=behind, accent=accent,
               exposure=exposure, through=through, lands=lands, shadow=shadow, ground=ground, thing=thing, **base)
    out = re.sub(r'\s+$', '', out)
    out = out.replace('; .', '.').replace('; ;', ';').replace(' .', '.').replace('  ', ' ')
    if lang == 'zh':
        out = out.replace('；。', '。').replace('。。', '。').replace('；；', '；')
    if rc == 'behind_cam' and sc == 'close':
        rep.append('F-LIGHT-FLAT')
    return {'line': out, 'rel': round(rel), 'rel_class': rc, 'recipe': override or recipe, 'size_class': sc,
            'angle_class': ac, 'report': rep}


def light_key_names(sc):
    """The place's key light source and its bounces as the prompt names them (both languages, the longest first)."""
    L_ = sc.place.get('light') if isinstance(sc.place.get('light'), dict) else {}
    key = L_.get('key') if isinstance(L_.get('key'), dict) else {}
    out = []
    # the key and the bounces are where the light comes from (a fill "lifted by the flicker through the viewing port"
    # needs no view of the port)
    srcs = [key.get('what')] + [x.get('what') for x in (L_.get('bounce') or []) if isinstance(x, dict)] + \
        [(L_.get('second') or {}).get('phrase') if isinstance(L_.get('second'), dict) else None]
    for lg in ('en', 'zh'):
        for v in srcs:
            t = T(v, lg) if v else ''
            if t and len(t) >= 3:
                out.append(t)
    for v in list(getattr(sc, 'light_names', None) or []):
        if v and v not in out:
            out.append(v)
    return sorted(set(out), key=len, reverse=True)


def twin_source(sc):
    """the key light's source when two props share its name or its sheet (two candles): {'noun': {en,
    zh}, 'keys': [prop keys]} or None. Cached per scene."""
    if hasattr(sc, '_twin'):
        return sc._twin
    sc._twin = None
    L_ = sc.place.get('light') if isinstance(sc.place.get('light'), dict) else {}
    key = L_.get('key') if isinstance(L_.get('key'), dict) else {}
    kw_en = (canon(key.get('what')) + ' ' + str(key.get('type') or '')).lower()
    kw_zh = T(key.get('what'), 'zh') if key.get('what') else ''
    W = lib()['v401']['twin']
    groups = {}
    for pk in sc.props:
        th = sc.things.get(pk) or {}
        en = re.sub(W['ordinal_en'], '', canon(th.get('name') or pk).lower().strip())
        en = re.sub(r'^(?:the|a|an)\s+', '', en).strip()
        noun_en = en.split()[-1] if en.split() else ''
        noun_zh = re.sub(W['ordinal_zh'], '', T(th.get('name'), 'zh') or '')
        gk = th.get('sheet') or noun_en
        if gk:
            groups.setdefault(gk, []).append((pk, noun_en, noun_zh))
    for gk, items in groups.items():
        if len(items) < 2:
            continue
        noun_en = items[0][1]
        noun_zh = next((x[2] for x in items if x[2]), '')
        if noun_en and re.search(r'\b' + re.escape(noun_en) + r's?\b', kw_en) or (noun_zh and noun_zh in kw_zh):
            sc._twin = {'noun': {'en': noun_en, 'zh': noun_zh or noun_en}, 'keys': [x[0] for x in items]}
            break
    return sc._twin


def twin_rows(sc, pk):
    pv = sc.props.get(pk)
    return [r for r in ((pv.get('states') if isinstance(pv, dict) else None) or [])
            if isinstance(r, (list, tuple)) and len(r) > 3 and isinstance(r[1], (int, float)) and isinstance(r[2], (int, float))]


def twin_lit(sc, pk, t):
    """(lit, place words in the build language) of a twin prop at second t, from its state row; lit None = unknown."""
    W = lib()['v401']['twin']
    rows = twin_rows(sc, pk)
    for r in rows:
        if r[1] <= t < r[2] or (r is rows[-1] and t >= r[2] - 1e-6):
            lab = canon(r[0]) + ' ' + T(r[0], 'zh')
            lit = False if (re.search(W['unlit_en'], lab, re.I) or re.search(W['unlit_zh'], lab)) else (
                True if (re.search(W['lit_en'], lab, re.I) or re.search(W['lit_zh'], lab)) else None)
            return lit, sc.T(r[3]).strip().rstrip('.。')
    return None, ''


def twin_name(sc, tw, ts, te):
    """the lit twin(s) named by state and place for the window [ts, te): "the lit candle on the corner
    table", "the two lit candles on the corner table", or the first with the change ("(two lit candles there from 5 s)")."""
    W = lib()['v401']['twin']
    lang = sc.lang
    noun = tw['noun'][lang] if lang == 'zh' else tw['noun']['en']

    def at(t):
        lit = [(pk, twin_lit(sc, pk, t)[1]) for pk in tw['keys'] if twin_lit(sc, pk, t)[0]]
        return lit
    cuts = sorted(set(float(r[1]) for pk in tw['keys'] for r in twin_rows(sc, pk) if ts < float(r[1]) < te))

    def words(lit, short=False):
        if not lit:
            return None
        place = re.split(r',\s|，|\bbeside\b|旁边|挨着', lit[0][1])[0].strip()
        if lang == 'zh':
            place = re.sub(r'^在', '', place)
        mw = ZG.head_mw(noun, '支') if lang == 'zh' else ''     # 支 for a candle, 盏 for a lamp
        nz = ZG.numeral(len(lit)) if lang == 'zh' else num_word(len(lit), lang)
        if short:
            return fill(T(W['one_short' if len(lit) == 1 else 'many_short'], lang), noun=noun, n=nz, mw=mw)
        return fill(T(W['one' if len(lit) == 1 else 'many'], lang), noun=noun, place=place, n=nz, mw=mw)
    first = words(at(ts + 0.01))
    if not first:
        return None
    for c in cuts:
        later = at(c + 0.01)
        if later and len(later) != len(at(ts + 0.01)):
            return fill(T(W['then'], lang), first=first, then=words(later, True), t=fmt_t(c))
    return first


def state_words(sc, key, j, r):
    """(state, where) of a prop state row in the build language. In Chinese
    the state's own Chinese name is printed, never its English key ("in his hands"); a name the where already starts
    with is said once (合着，合着压在… -> 合着压在…); a state with no Chinese at all is printed as written, with an F-LANG
    check naming the field."""
    where = sc.T(r[3]).strip().rstrip('.。') if len(r) > 3 else ''
    name = r[0]
    if sc.lang != 'zh':
        return sc.T(name), where
    where = zh_loc(sc, where)
    nz = name.get('zh') if isinstance(name, dict) else (name if isinstance(name, str) and RX['han'].search(name) else '')
    if nz:
        return ('' if where.startswith(nz) else nz), where
    if where and RX['han'].search(where):
        return '', where
    en = canon(name)
    note = ('props.%s.states[%d]' % (key, j), en)
    if note not in sc.zh_missing:
        sc.zh_missing.append(note)
    return en, where


def twin_rewrite(sc, text, ts, te):
    """LIGHT, VIEW and STYLE name the lit twin by state and place: the key's own words and a bare
    "the candle" / 蜡烛 become the state-qualified name."""
    tw = twin_source(sc)
    if not tw or not text:
        return text
    nm = twin_name(sc, tw, ts, te)
    if not nm:
        return text
    lang = sc.lang
    L_ = sc.place.get('light') or {}
    kw = T((L_.get('key') or {}).get('what'), lang) if (L_.get('key') or {}).get('what') else ''
    if kw and len(kw) >= 3:
        text = text.replace(kw, nm)
    W = lib()['v401']['twin']
    if lang == 'zh':
        n = tw['noun']['zh']
        bare = fill(W['bare_zh'], noun=n)
        parts = re.split('(' + re.escape(nm) + ')', text)
        text = ''.join(x if x == nm else re.sub(r'(?<!点着的)(?<!没点着的)(?<!第二支)(?<!两支)(?<!那支)' + re.escape(n), bare, x)
                       for x in parts)
    else:
        n = tw['noun']['en']
        parts = re.split('(' + re.escape(nm) + ')', text)
        text = ''.join(x if x == nm else re.sub(r'\b([Tt])he (?!lit |unlit |second |first |two |other )' + re.escape(n) + r'\b(?!s\b)',
                                                lambda m: m.group(1) + 'he lit ' + n, x) for x in parts)
    return text


def twin_unlit_holder(sc, b):
    """the shot's subject carries an unlit twin during the shot (never "below @x's face" then)."""
    tw = twin_source(sc)
    if not tw:
        return False
    who = b.get('fwho') or b.who
    for pk in tw['keys']:
        lit, place = twin_lit(sc, pk, (float(b.ts) + float(b.te)) / 2.0)
        if lit is False and (holder(sc, pk, b.i) == who or (who and who in (place or ''))):
            return True
    return False


def accent_in_view(sc, b):
    """False when the place's light accent ("the pink neon in the window") is a mark of the plan this
    shot's set-up does not see; True otherwise (no plan, or an accent that names no mark)."""
    blk = sc.blk
    if not blk or not blk.marks or b.setup not in blk.setups:
        return True
    acc = (sc.place.get('light') or {}).get('accent') if isinstance(sc.place.get('light'), dict) else None
    nm = canon(acc.get('what')) if isinstance(acc, dict) else ''
    if not nm:
        return True
    mk = blk._match_place_zh(nm) if RX['han'].search(nm) else blk._match_place(nm)
    if mk not in blk.marks:
        return True
    return blk._mark_visible(mk, b.setup, shot_hfov(sc, b)) == 'ok'


def light_src_in_view(sc, b):
    """: False when the place's key light is a mark of the plan that this shot's set-up does not see (out of the
    field, behind the lens or at its own spot); True otherwise (no plan, or a source that is not a mark)."""
    blk = sc.blk
    if not blk or not blk.marks or b.setup not in blk.setups:
        return True
    key = (sc.place.get('light') or {}).get('key') if isinstance(sc.place.get('light'), dict) else None
    nm = canon((key or {}).get('src') or (key or {}).get('what') or (key or {}).get('name')) if isinstance(key, dict) else ''
    if not nm:
        return True
    mk = blk._match_place_zh(nm) if RX['han'].search(nm) else blk._match_place(nm)
    if mk not in blk.marks:
        return True
    return blk._mark_visible(mk, b.setup, shot_hfov(sc, b)) == 'ok'


def light_line(sc, b, V, face):
    L = lib()
    lang = sc.lang
    pl = sc.place
    if sc.newlight and b.setup in sc.setups:
        A = dict(L['angles'], **L['angles_forced'])[b.angle]
        third = 'C' if (sc.vertical and b.size in ('close', 'tight')) else ('L' if b.third == 'left' else 'R')
        lsize = b.size if (b.who is not None or b.size == 'insert') else 'full'    # no face, no face recipe
        shot = {'who': V['who'], 'size': lsize, 'angle': b.angle, 'setup': b.setup, 'third': third, 'view': b.view,
                'register': sc.register, 'beat': b.type, 'aspect': sc.aspect, 'thing': V['thing'],
                'src_in_view': light_src_in_view(sc, b), 'accent_in_view': accent_in_view(sc, b),
                'no_sun_ahead': not WR.frame_full(sc)}
        pr = practical_light(sc, b)
        if pr:
            # the practical's own bearing from the subject and the source as this set-up sees it
            shot.update(rel=pr['rel'], src_vis=pr['vis'], overhead=pr['overhead'], src_in_view=pr['vis'] == 'ok',
                        src_names=pr['names'])
        lt_ = card_light(sc)      # the bible's light plus the card's own sky for a sunlit exterior
        if twin_unlit_holder(sc, b) and ((lt_.get('key') or {}).get('el') or lib()['light_gen']['sources'].get((lt_.get('key') or {}).get('type'), {}).get('el')) == 'below':
            # the lit twin is not below the face of the one who carries the unlit one
            lt_ = dict(lt_, key=dict(lt_['key'], el='low'))
        place = {'light': lt_, 'setups': sc.setups, 'ground': pl.get('ground'), 'cold': is_cold(sc)}
        r = lightgen(place, shot, lang)
        for code in r['report']:
            if code == 'F-LIGHT-FLAT':
                # a CHECK, with the
                # set-ups that keep the key ahead or to the side of this face
                FL = lib()['v353']['flat']
                alt = [k for k in sc.setup_keys if k != b.setup and sees_ok(sc, b, k)
                       and lg_rel_class(setup_rel(pl, sc.setups[k])) != 'behind_cam']
                sc.checks.append(('shot %d' % (b.i + 1), 'F-LIGHT-FLAT', fill(FL['check'], n=b.i + 1, alt=fill(FL['alt'], list=', '.join(alt)) if alt else FL['none'])))
            elif code == 'F-LIGHT-NOGLOW' and face:
                sc.tips.append('shot %d (set-up %s): nothing glows in this view; the line uses the key\'s landing. '
                               'A set-up that looks toward a glow reads better.' % (b.i + 1, b.setup))
        b.light_rc = r['rel_class']
        return r['line']
    rel = sun_rel(sc, b.setup) if b.setup else None
    if rel is not None:
        S = L['sun']
        sun = pl['sun']
        colour = sc.T(sun.get('colour')) or T(S['colour_default'], lang)
        bounce = sc.T(pl.get('bounce')) or T(S['bounce_default'], lang)
        sside = 'right' if rel > 0 else 'left'
        sw = side_word(sside, lang)
        ow = side_word(opp(sside), lang)
        el = float(sun.get('el', 30))
        ar = abs(rel)
        if ar <= 35 and not WR.frame_full(sc):
            ar = 36.0       # 2.4.0: no sun disc in frame, no silhouettes against it: the sun stands beyond the frame edge
        if not face:
            key = 'short_ahead' if ar <= 35 else ('short_side' if ar <= 110 else 'short_behind')
            return fill(T(S[key], lang), side=sw, other=ow, colour=colour)
        if ar <= 35:
            disc = el <= 30 or (b.angle == 'low_under' and el <= 60)
            key = 'ahead_disc' if disc else 'ahead_glow'
        elif ar <= 110:
            key = 'side'
        else:
            key = 'behind'
        ge = fill(T(S['glow_edge'], lang), side=sw)
        return fill(T(S[key], lang), side=sw, other=ow, who=V['who'], colour=colour, bounce=bounce, glow_edge=ge)
    if not face:
        return ''
    D = L['light']['defaults']
    su = sc.setups.get(b.setup, {})

    def g(k):
        v = su.get(k) if k == 'behind' else pl.get(k)
        return sc.T(v) or T(D[k], lang)
    glows = pl.get('glows') or []
    glow = sc.T(glows[b.i % len(glows)]) if glows else T(D['glow'], lang)
    kw = dict(behind=g('behind'), who=V['who'], key=g('key'), edge=g('edge'), bounce=g('bounce'), catch=g('catch'),
              pools=g('pools'), glow=glow, other=V['other'])
    if b.size in ('close', 'tight') or su.get('toward_key'):
        key = 'close'
    else:
        key = 'medium'
    return fill(T(L['light'][key], lang), **kw)


def weather_dir(sc, b):
    w = sc.weather
    d = w.get('dir')
    if isinstance(d, (int, float)) and b.setup in sc.setups:
        r = (float(d) - setup_world(sc, b.setup) + 540) % 360 - 180
        if abs(r) <= 45:
            return 'depth'
        if abs(r) >= 135:
            return 'lens'
        return 'right' if r > 0 else 'left'
    if d in ('left', 'right', 'lens', 'depth'):
        return d
    return 'right' if b.third == 'left' else 'left'


def weather_kind(sc):
    """The scene's weather kind. 4.0: the wind carries what the place has (sea spray, grass seed, dust and
    paper, snow, leaves only where trees are named): spec weather.debris, else the place's weather.debris (a key of
    weather.debris.kinds or free text), else the first kind whose cue matches the place's own words, else dust."""
    k = getattr(sc, '_wkind', None)
    if k is not None:
        return k
    W = lib()['weather']
    kind = W['kinds'].get(sc.weather.get('kind'), W['kinds']['fog'])
    if sc.weather.get('kind') == 'wind':
        D = W['debris']
        pw = sc.place.get('weather') if isinstance(sc.place.get('weather'), dict) else {}
        want = sc.weather.get('debris') or pw.get('debris')
        if isinstance(want, str) and want in D['kinds']:
            ent = D['kinds'][want]
        elif isinstance(want, (str, dict)) and want:
            ent = {'noun': want, 'veil': want, 'cross': {lg: fill(D['free'][lg], noun=T(want, lg)) for lg in ('en', 'zh')}}
        else:
            pl = sc.place
            parts = [pl.get(x) for x in ('name', 'map', 'ground', 'sky', 'sound', 'stage')] + list(pl.get('landmarks') or [])
            blob = ' '.join(canon(x) + ' ' + T(x, 'zh') for x in parts if x)
            blob = re.sub(D['neg_zh'], ' ', re.sub(D['neg_en'], ' ', blob, flags=re.I))
            hit = next((x for x in D['order'] if re.search(D['kinds'][x]['rx_en'], blob, re.I) or re.search(D['kinds'][x]['rx_zh'], blob)),
                       D['default'])
            ent = D['kinds'][hit]
        kind = dict(kind, noun=ent['noun'], cross=ent['cross'], veil=ent.get('veil') or ent['noun'])
    sc._wkind = kind
    return kind


def weather_indoor(sc):
    """rain, snow, sand, dust or wind in a place marked as an interior (`exterior: false`, a room or a vehicle):
    the weather stays outside the windows; fog, haze, smoke and steam are air and stay in the room."""
    return bool(sc.weather) and sc.place.get('exterior') is False and \
        sc.weather.get('kind') in lib()['weather'].get('indoor_kinds', ())


def weather_line(sc, b, V):
    if not sc.weather:
        return ''
    L = lib()
    lang = sc.lang
    W = L['weather']
    kind = weather_kind(sc)
    if weather_indoor(sc):
        return ''       # inside a room or a vehicle the rain stays outside: the global WEATHER line says so, once
    dens = sc.weather.get('density') if sc.weather.get('density') in W['veil'] else 'medium'
    noun = T(kind.get('veil') or kind['noun'], lang)
    cross = T(kind['cross'], lang)
    d = weather_dir(sc, b)
    dirw = T(W['dirs'][d], lang)
    if b.size == 'insert':
        bend = fill(T(W['bend_insert'], lang), noun=noun, thing=V['thing'] or V['who'])
    elif b.who is None:
        bend = fill(T(lib()['v40_auto']['nobody']['bend'], lang), who=V['who'], dir=dirw)    # a thing has no clothes
    else:
        cloth = sc.T(sc.P(b.who).get('cloth')) or T(W['cloth_default'], lang)
        bend = fill(T(W['bend'], lang), poss=poss(V['who'], cloth, lang), dir=dirw)
    veil = fill(T(W['veil'][dens], lang), noun=noun, who=V['who'], obj=sc.pron(b.who, 'obj'))
    if sc.far and dens in ('dense', 'medium') and b.size != 'insert':
        veil += fill(T(W['patch'], lang), noun=noun, far=', '.join(sc.label(f['who']) for f in sc.far))
    keep = fill(T(W['keep'][kind.get('keep', 'drift')], lang), noun=noun)      # the noun, never 它
    return fill(T(W['line'], lang), cross=cross, bend=bend, veil=veil, keep=keep)


def weather_verb_zh(sc):
    """下着 rain or snow, 弥漫着 fog, haze, steam or smoke, 刮着 dust or sand."""
    V = lib()['weather']['verbs_zh']
    k = sc.weather.get('kind')
    if k == 'wind':
        pw = sc.place.get('weather') if isinstance(sc.place.get('weather'), dict) else {}
        d = sc.weather.get('debris') or pw.get('debris')
        if isinstance(d, str) and d in V:
            return V[d]
        noun = T(weather_kind(sc).get('noun'), 'zh')
        for rx, verb in V['by_noun']:
            if re.search(rx, noun):
                return verb
        return V['wind']
    return V.get(k, V['default'])


def A_cls(b):
    L = lib()
    return dict(L['angles'], **L['angles_forced'])[b.angle]['class']


PRON_RX = re.compile(r"\b(he|him|his|she|her|hers|they|them|their)\b|(他|她)", re.I)
PRON_KIND = {'he': 'he', 'him': 'he', 'his': 'he', 'she': 'she', 'her': 'she', 'hers': 'she', 'they': 'they',
             'them': 'they', 'their': 'they', '他': 'he', '她': 'she'}


def person_refs(sc, text, present):
    """[(position, person)] for every tag, name or pronoun in a text that points at one of the present people."""
    refs = []
    for p in present:
        names = {p}
        for k in ('name', 'tag'):
            for lg in ('en', 'zh'):
                n = T(sc.P(p).get(k), lg)
                if n:
                    names.add(n)
        for n in names:
            if not n or len(n) < 2:
                continue
            pat = re.escape(n) if RX['han'].search(n) or n.startswith('@') else r'(?<![A-Za-z])' + re.escape(n) + r'(?![A-Za-z])'
            for m in re.finditer(pat, text, re.I):
                refs.append((m.start(), p))
    for m in PRON_RX.finditer(text):
        kind = PRON_KIND.get(m.group(0).lower(), 'they')
        cand = [p for p in present if (sc.P(p).get('pronoun') or 'they') == kind]
        if cand:
            refs.append((m.start(), cand[0]))   # present starts with the beat's own who and with
    return sorted(refs)


def limbs_fix(sc, b, do, where, V):
    """F-LIMBS on the right person: a plural limb turns singular only when it belongs to a one-armed person, by its own possessive or, without
    one, by the clause's subject. A grip by a one-armed person adds the one-handed line for that person."""
    L = lib()
    FL = L['fixes']['F-LIMBS']
    lang = sc.lang
    dl = 'zh' if RX['han'].search(do) else 'en'
    present = [p for p in dict.fromkeys([b.who, b['with']] + RX['tag'].findall(do) + list(sc.cast) + list(sc.extras))
               if p and p in sc.people]
    if not any(sc.one_armed(p) for p in present):
        return do
    pieces = re.split(r'([;；。])', do)
    subject = b.who
    gripped = []
    for k in range(0, len(pieces), 2):
        clause = pieces[k]
        refs = person_refs(sc, clause, present)
        if refs:
            subject = refs[0][1]
        csub = subject

        def owner_at(pos, text, own=None):
            if own:
                kind = PRON_KIND.get(own.lower())
                cand = [p for p in present if (sc.P(p).get('pronoun') or 'they') == kind]
                if len(cand) == 1:
                    return cand[0]
                if csub in cand:
                    return csub
                return cand[0] if cand else None
            before = [p for q, p in refs if q < pos]
            return before[-1] if before else csub

        for pat, r in FL[dl]:
            refs = person_refs(sc, clause, present)

            def rep(m):
                own = re.match(r'(?:both\s+)?(his|her|their)\b', m.group(0), re.I)
                who = owner_at(m.start(), clause, own.group(1) if own else None)
                if who and sc.one_armed(who):
                    W = L['words']['pron']
                    pos = W.get(sc.P(who).get('pronoun') or 'they', W['they'])['pos']
                    return fill(r, pos=pos, side=side_word(sc.arm_side(who), 'en'), side_zh=side_word(sc.arm_side(who), 'zh'))
                return m.group(0)
            clause = re.sub(pat, rep, clause, flags=re.I if dl == 'en' else 0)
        refs = person_refs(sc, clause, present)
        gm = re.search(FL['grip_' + dl], clause, re.I if dl == 'en' else 0)
        if gm:
            g = owner_at(gm.start(), clause)
            if g and sc.one_armed(g) and g not in gripped:
                gripped.append(g)
        pieces[k] = clause
    new = ''.join(pieces)
    if new != do:
        sc.fixes.append((where, 'F-LIMBS', do, new))
    b.do_events = new          # the action itself, for the events in GOAL; the grip lines stay in the shot
    for g in gripped:
        new = new.rstrip('.。') + ('；' if lang == 'zh' else '; ') + fill(T(FL['grip_line'], lang), who=sc.label(g), hand=sc.hand(g))
    return new


def grab_texts(b, do_c, do_z):
    """the beat's own act words in both languages: do, by and turn.by."""
    tn = b.get('turn') if isinstance(b.get('turn'), dict) else {}
    return ' '.join(x for x in (do_c, do_z, canon(b.get('by')), T(b.get('by'), 'zh'), canon(tn.get('by')),
                                T(tn.get('by'), 'zh')) if x)


def grab_only(b, do_c, do_z):
    """a hit beat whose own acts name a grab, a hold or a struggle and no blow, and that gives no blow field (contact,
    contacts, target, power): it plays the writer's act, never strikes the template would invent."""
    if any(b.get(k) for k in ('contact', 'contacts', 'target', 'power')):
        return False
    txt = grab_texts(b, do_c, do_z)
    if RX['blow_en'].search(txt) or RX['blow_zh'].search(txt):
        return False
    return bool(RX['grab_en'].search(txt) or RX['grab_zh'].search(txt) or RX['struggle_en'].search(txt) or RX['struggle_zh'].search(txt))


def beat_power(sc, b):
    """The force of a blow: the beat's `power` (tap, light, firm, full or 0-3), else the words of the beat."""
    P5 = lib()['v351']['pad']
    pw = b.get('power')
    con = b.get('contact') if isinstance(b.get('contact'), dict) else {}
    if pw is None:
        pw = con.get('power')
    if isinstance(pw, (int, float)) and not isinstance(pw, bool):
        return ['tap', 'light', 'firm', 'full'][max(0, min(3, int(pw)))]
    if pw in P5['power_rung']:
        return pw
    text = (b.get('do_c') or '') + ' ' + canon(con.get('cause'))
    for k in ('tap', 'full', 'light'):
        if RX['power_' + k].search(text):
            return k
    if blow_count(sc, b)[2] in ('slap', 'slap_body'):
        return 'light'      # a slap is a light blow unless the beat says otherwise
    return None


def stunt_pick(sc, key, default):
    """Stunt fights (spec `fight: "stunt"`): the weight, travel, burst and fight-camera lines of lib `stunt` replace the
    standard fight lines; any other spec keeps the standard ones. 2.3.0: a wrestling clip (`fight: "wrestle"`, or every
    contact a grip, a throw or a hold) takes the grappling lines of lib `wrestle` instead."""
    if wrestle_mode(sc):
        return lib().get('wrestle', {}).get(key) or default
    if str(sc.spec.get('fight') or '').lower() == 'stunt':
        return lib().get('stunt', {}).get(key) or default
    return default


def own_part(sc, who, part, lang):
    """2.3.0: a body part printed after "{near}'s" / "{near}的" loses the same owner written inside it ("@daud 的脚跟后面"
    -> "脚跟后面", "back of @daud's heel" -> "back of the heel"), so the owner is never said twice."""
    if not part or not who:
        return part
    lab = sc.label(who)
    p = part.strip()
    if lang == 'zh':
        p = re.sub(r'^\s*%s\s*的\s*' % re.escape(lab), '', p)
        p = re.sub(r'%s\s*的\s*' % re.escape(lab), '', p)
    else:
        p = re.sub(r"^\s*%s\s*['\u2019]s\s+" % re.escape(lab), '', p)
    return p.strip() or part


def owner_once(text, who_label, lang):
    """2.3.0: an owner said twice in a row is said once: "@daud 's back of @daud's heel" -> "the back of @daud's heel",
    "@daud 's @daud's heel" -> "@daud's heel", "@daud 的 @daud 的脚跟" -> "@daud 的脚跟"."""
    if not text or not who_label:
        return text
    L_ = re.escape(who_label)
    if lang == 'zh':
        return re.sub(r'(%s\s*的)\s*%s\s*的' % (L_, L_), r'\1', text)
    text = re.sub(r"%s\s*['\u2019]s\s+%s\s*['\u2019]s" % (L_, L_), who_label + "'s", text)
    return re.sub(r"%s\s*['\u2019]s\s+((?:[\w-]+\s+){1,3}of)\s+(%s\s*['\u2019]s)" % (L_, L_), r'the \1 \2', text)


def contact_grapple(con, b):
    """2.3.0: True when a contact is a grip, a throw or a hold (its `kind`, else its words and the beat's: grapple words
    and no strike word), False when it is a blow, None when its words say neither."""
    W = lib()['wrestle']
    k = str((con or {}).get('kind') or '').lower()
    if k in W['contact_kinds']:
        return True
    if k in W['strike_kinds']:
        return False
    en = ' '.join(T(x, 'en') for x in ((con or {}).get('cause'), (con or {}).get('part'), (con or {}).get('end'), b.get('do')) if x)
    zh = ' '.join(T(x, 'zh') for x in ((con or {}).get('cause'), (con or {}).get('part'), (con or {}).get('end')) if x)
    if en.strip() and not RX['han'].search(en):
        if re.search(W['strike_en'], en, re.I):
            return False
        return True if re.search(W['grapple_en'], en, re.I) else None
    if re.search(W['strike_zh'], zh):
        return False
    return True if re.search(W['grapple_zh'], zh) else None


def wrestle_mode(sc):
    """2.3.0: the clip plays as wrestling: `fight: "wrestle"`, or (any fight but pads, a drill or sparring) every
    contact of the clip is a grip, a throw or a hold. Then no strike noun and no blow is named: the fight lines, the
    body line, the camera and the closing lines are the grappling ones."""
    cached = sc.__dict__.get('_wrestle')
    if cached is not None:
        return cached
    f = str(sc.spec.get('fight') or '').lower()
    if f in ('wrestle', 'wrestling', 'grapple'):
        out = True
    elif f in ('pads', 'pad', 'drill', 'spar', 'sparring'):
        out = False
    else:
        cons = [(b.get('contact'), b) for b in (sc.spec.get('beats') or []) if isinstance(b, dict) and isinstance(b.get('contact'), dict)]
        verdicts = [contact_grapple(c, b) for c, b in cons]
        out = bool(verdicts) and all(v is True for v in verdicts)
    sc._wrestle = out
    return out


def beat_pad(sc, b):
    """Pad work, sparring or a drill: the spec's fight, the contact's kind, or a pad named by the beat."""
    f = sc.spec.get('fight')
    if f in ('pads', 'pad', 'drill', 'spar', 'sparring'):
        return True
    con = b.get('contact') if isinstance(b.get('contact'), dict) else {}
    if con.get('kind') in ('pad', 'pads', 'drill', 'spar'):
        return True
    blob = ' '.join([canon(b.thing_c), canon(con.get('on')), b.get('do_c') or ''])
    return bool(RX['pad'].search(blob))


def pad_holder(sc, b, attacker=None):
    """The person who holds the pad in this beat; 4.0 B45: never the attacker (a pad in the attacker's hand is a weapon)."""
    for key, pv in sc.props.items():
        th = sc.things.get(key) or {}
        names = ' '.join([key, canon(th.get('name')), canon(th.get('tag'))])
        if RX['pad'].search(names):
            h = holder(sc, key, b.i, at_end=False) or holder(sc, key, b.i)
            if h and h != attacker:
                return h
    return None


def pad_weapon(sc, b, attacker):
    """the beat's pad is held by the attacker (\"slaps him with the pad\"): a thing that hits, not pad work."""
    if not attacker:
        return False
    for key, pv in sc.props.items():
        th = sc.things.get(key) or {}
        names = ' '.join([key, canon(th.get('name')), canon(th.get('tag'))])
        if RX['pad'].search(names) and attacker in (holder(sc, key, b.i, at_end=False), holder(sc, key, b.i)):
            return True
    return bool(re.search(r'\bwith (?:the|a|his|her|their) (?:focus )?pad\b', b.get('do_c') or '', re.I)) and not pad_holder(sc, b, attacker)


BLOW_NOUN_EN = [(r'\bslap', 'slap'), (r'\bpunch|\bjabs?\b|\bhooks?\b|\buppercut', 'punch'), (r'\bkick', 'kick'), (r'\bheadbutt', 'headbutt'),
                (r'\belbows? (?:him|her|them|@)', 'elbow'), (r'\bknees? (?:him|her|them|@)', 'knee'), (r'\bshoves?\b', 'shove'),
                (r'\bslam(?:s|med|ming)?\b|\bdrives? (?:him|her|them|@[\w\-]+) (?:back )?into\b', 'slam')]
# 2.0.2: 撞向 / 撞在 is a slam into something (a door, a wall), never a headbutt; a headbutt is 头撞 / 头槌 / 用头撞
BLOW_NOUN_ZH = [(r'耳光|巴掌|(?<!一)扇(?![子门窗形])', 'slap'), (r'拳', 'punch'), (r'踢|一脚', 'kick'), (r'头撞|头槌|用头撞|用头顶', 'headbutt'), (r'肘', 'elbow'),
                (r'膝撞', 'knee'), (r'撞向|撞在|撞上|砸向|砸在', 'slam'), (r'推', 'shove')]
BLOW_VERB_EN = re.compile(r'\b(?:slap|punch|hit|strike|struck|kick|elbow|knee|shove|headbutt|tackle|smack|swat|jab|slam|drive)(?:s|es|ed|ped|med)?\b', re.I)
BLOW_VERB_ZH = re.compile(r'拍|打|扇|踢|推|撞|砸|击|揍|捶')
BLOW_WITH_EN = re.compile(r'\bwith (?:his|her|their|the|a|an|one|both)(?: (?:left|right|open|bare|flat|free|other))?\s+$', re.I)
BLOW_TARGET_EN = re.compile(r'\b(?:slap|punch|hit|strike|kick|elbow|knee|shove|headbutt|tackle|smack|swat|jab|slam|drive)(?:s|es|ed|ped|med)?\s+(@[\w\-]+)', re.I)
BLOW_TARGET_ZH = re.compile(r'(?:拍|打|扇|踢|推|撞|砸|揍|捶)(?:了|向|中|在)?(?:一下|一拳|一脚|一巴掌|两拳|几下)?\s*(@[\w\-]+)')
BLOW_N_EN = re.compile(r'\b(once|twice|three times|four times|five times|(?:a single|one|two|three|four|five|six) (?:blows?|punch(?:es)?|slaps?|kicks?|hits?|strikes?|jabs?))\b', re.I)
BLOW_N_ZH = re.compile(r'([一两二三四五六])(?:拳|脚|巴掌|记|下|个耳光)')
_BLOW_N = {'once': 1, 'twice': 2, 'three times': 3, 'four times': 4, 'five times': 5, 'a single': 1, 'one': 1, 'two': 2, 'three': 3,
           'four': 4, 'five': 5, 'six': 6, '一': 1, '两': 2, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6}


def blow_count(sc, b):
    """(the number of blows the beat's words give, or None; an exchange; the blow's noun key). `contacts` wins;
    'once', 'twice', 'two punches', 一拳; else the blow verbs of the beat's people, one verb = one blow."""
    text, z = b.get('do_c') or '', b.get('do_z') or ''
    noun = next((n for rx, n in BLOW_NOUN_EN if re.search(rx, text, re.I)), None) or \
        next((n for rx, n in BLOW_NOUN_ZH if re.search(rx, z)), None) or 'blow'
    if noun == 'slap' and not blow_on_face(sc, b):
        noun = 'slap_body'      # 2.0.2: a slap on the arm or the back is 一巴掌, never 耳光 (a slap on the face)
    cn = b.get('contacts')
    if isinstance(cn, int) and not isinstance(cn, bool) and cn > 0:
        return cn, cn >= 2, noun
    W = lib()['v40_auto']['blow']
    if re.search(W['exchange_en'], text, re.I) or (z and re.search(W['exchange_zh'], z)):
        return None, True, noun
    m = BLOW_N_EN.search(text)
    if m:
        w = m.group(1).lower()
        n = _BLOW_N.get(w) or _BLOW_N.get(w.split()[0] if not w.startswith('a single') else 'a single', 1)
        return n, n >= 2, noun
    mz = BLOW_N_ZH.search(z) if z else None
    if mz:
        n = _BLOW_N.get(mz.group(1), 1)
        return n, n >= 2, noun
    k = len(RX['hit'].findall(text)) or (len(RX['hit'].findall(z)) if z else 0)
    if k == 1:
        return 1, False, noun
    if k >= 2:
        return k, True, noun
    return None, False, noun


def blow_part_key(sc, b):
    """The key (lib v40_auto.blow.parts) of the body part the beat's words hit, or None. 2.0.2: the part the writer names
    after the blow verb wins ("slaps @ray's arm" is the arm, never the jaw); a part after "with his" is the hand that
    strikes, not the one struck; else the first face or torso part anywhere in the words (the old reading)."""
    BW = lib()['v40_auto']['blow']
    P = BW['parts']
    text, z = b.get('do_c') or '', b.get('do_z') or ''
    rx = re.compile(r'\b(' + '|'.join(sorted(P, key=len, reverse=True)) + r')s?\b', re.I)
    vm = BLOW_VERB_EN.search(text)
    if vm:
        for m in rx.finditer(text, vm.end()):
            if BLOW_WITH_EN.search(text[max(vm.end(), m.start() - 40):m.start()]):
                continue
            return m.group(1).lower()
    if z:
        vz = BLOW_VERB_ZH.search(z)
        if vz:
            tail = z[vz.end():]
            hits = [(tail.find(v['zh']), k) for k, v in P.items() if v.get('zh') and tail.find(v['zh']) >= 0]
            if hits:
                return min(hits)[1]
    old = [k for k in P if k in BW.get('face_parts', []) or k in ('ribs', 'stomach', 'chest', 'shoulder')]
    m = re.search(r'\b(' + '|'.join(old) + r')\b', text, re.I)
    if m:
        return m.group(1).lower()
    for k in old:
        if z and P[k]['zh'] in z:
            return k
    return None


def blow_part(sc, b, lang):
    """The body part the beat's words hit ("across the cheek", "slaps @ray's arm"), in the build language, or None."""
    k = blow_part_key(sc, b)
    return T(lib()['v40_auto']['blow']['parts'][k], lang) if k else None


def blow_on_face(sc, b):
    """does the blow land on the face or the head? The contact's part, else the part the words name; no part named
    reads as the face (a slap with no part is a slap on the face)."""
    BW = lib()['v40_auto']['blow']
    con = b.get('contact') if isinstance(b.get('contact'), dict) else {}
    cp = canon(con.get('part')).lower().strip() if con.get('part') else ''
    if cp:
        return any(re.search(r'\b%s\b' % re.escape(BW['parts'][k]['en']), cp) for k in BW.get('face_parts', []))
    k = blow_part_key(sc, b)
    return k is None or k in BW.get('face_parts', [])


def not_standing(sc, tags, t):
    """2.0.2: is any of tags seated, kneeling, crouching or lying at t (the blocking's posture)?"""
    blk = getattr(sc, 'blk', None)
    if not blk or t is None:
        return False
    for x in tags:
        if x and x in getattr(blk, 'tags', ()):
            try:
                if blk.pose(x, float(t)) in ('sits', 'lies', 'kneels', 'crouches'):
                    return True
            except (TypeError, ValueError, KeyError):
                continue
    return False


def blow_target(sc, b):
    """2.0.2: the person the blow verb of `do` names ("slaps @ray's arm" -> @ray), when they are in the scene, else None."""
    text, z = b.get('do_c') or '', b.get('do_z') or ''
    for rx, t in ((BLOW_TARGET_EN, text), (BLOW_TARGET_ZH, z)):
        m = rx.search(t or '')
        if m and m.group(1) in sc.people and m.group(1) != b.who:
            return m.group(1)
    return None


def animal_species_zh(sc, tag):
    """the species in Chinese: the bible's zh, else the Chinese default of an English species
    ("goat" -> 山羊), else the name's zh; an English word left is an F-LANG check naming the field."""
    P = sc.P(tag)
    for k in ('species', 'name'):
        v = P.get(k)
        z = v.get('zh') if isinstance(v, dict) else (v if isinstance(v, str) and RX['han'].search(v) else None)
        if z:
            return z
        en = canon(v)
        if en and ZG.species_zh(en):
            return ZG.species_zh(en)
    en = canon(P.get('species')) or canon(P.get('name')) or tag
    note = ('bible %s species' % tag, en)
    if note not in sc.zh_missing:
        sc.zh_missing.append(note)
    return en


def drawn_medium(sc):
    """True when the project is drawn or animated, not photographed: the spec's or the bible's `medium` ("drawn" /
    "photo"), else read from the style anchor (lib_cd.json style.drawn_rx)."""
    got = getattr(sc, '_drawn', None)
    if got is None:
        m = ''
        for src in (getattr(sc, 'spec', None) or {}, getattr(sc, 'bible', None) or {}):
            if isinstance(src, dict) and isinstance(src.get('medium'), str):
                m = src['medium'].strip().lower()
                break
        if m in ('drawn', 'photo'):
            got = m == 'drawn'
        else:
            try:
                rx = WR.CD.lib()['style'].get('drawn_rx')
                got = bool(rx and re.search(rx, WR.CD.style_text(sc) or ''))
            except Exception:
                got = False
        sc._drawn = got
    return got


def animal_eyes_line(sc, tag, lang):
    """the eye line of an animal's close shot. The animal's own `eyes` (bible or spec) print as written; with no
    `eyes`, a drawn project or `rewrite: advise` points at the reference picture; else the engine's dark-eye line."""
    A = lib()['v351']['animal']
    P = sc.P(tag)
    if 'F-ANIMAL-EYES' in sc.keep:
        return ''
    if P.get('eyes') and A.get('eyes_own'):
        return fill(T(A['eyes_own'], lang), eyes=eyes_text(sc, tag))
    if A.get('eyes_ref') and (drawn_medium(sc) or getattr(sc, 'rewrite', 'fix') == 'advise'):
        return T(A['eyes_ref'], lang)
    return T(A['eyes'], lang)


def animal_anatomy(sc, tag):
    A = lib()['v351']['animal']
    P = sc.P(tag)
    c = sc.animal_class(tag)
    if drawn_medium(sc) and A.get('anatomy_drawn', {}).get(c):
        A = dict(A, anatomy=A['anatomy_drawn'])     # a drawn animal keeps its sheet's design: no "real", no wet nose
    species = canon(P.get('species')) or canon(P.get('name')) or tag
    spz = animal_species_zh(sc, tag)
    base = {'en': fill(A['anatomy'][c]['en'], species=species, ground=T(sc.place.get('ground'), 'en') or 'the ground'),
            'zh': fill(A['anatomy'][c]['zh'], species=spz, ground=T(sc.place.get('ground'), 'zh') or '地面',
                       mw='一' + ZG.animal_mw(spz), mane=A['mane_zh']['mane'] if ZG.has_mane(spz) else A['mane_zh']['none'])}
    extra = P.get('anatomy')
    if extra:
        base = {lg: base[lg].rstrip('.。') + ('; ' if lg == 'en' else '；') + T(extra, lg) for lg in ('en', 'zh')}
    return base


def animal_cue(sc, b, V):
    """An animal plays with its head, ears, nostrils, tail and weight, never a human face."""
    L = lib()
    A = L['v351']['animal']
    lang = sc.lang
    c = sc.animal_class(b.who)
    feel_t = (canon(b.get('feel')) + ' ' + T(b.get('feel'), 'zh')).lower()
    mood = None
    for m in ('calm', 'effort', 'fear', 'alert'):
        if re.search(A['moods'][m], feel_t, re.I):
            mood = m
            break
    if not mood:
        mood = A['type_mood'].get(b.type, 'calm')
    feel = sc.T(b.get('feel'), 'shot %d feel' % (b.i + 1)) or T(A['mood_words'][mood], lang)
    cues = fill(T(A['cues'][c][mood], lang), toward=b.toward or '', ground=sc.T(sc.place.get('ground')) or T(L['words']['floor'], lang))
    return fill(T(A['line'], lang), who=V['who'], feel=feel, cues=cues)


def owner_named(sc, x, text):
    """an anatomy clause names its owner ('his own right ear' -> '@r 's own right ear', '他自己右耳' -> '@r 的右耳')."""
    if not text:
        return text
    lang = 'zh' if RX['han'].search(text) else 'en'
    lab = sc.label(x)
    for pat, rep in lib()['v353']['anatomy']['own_' + lang]:
        text = re.sub(pat, rep.replace('{label}', lab), text, flags=re.I if lang == 'en' else 0)
    return text


def anatomy_clauses(sc, x, an):
    """[(clause with its owner named, body part, side)] of an anatomy text: head, leg, arm or body; left, right or None."""
    txt = sc.T(an).strip().rstrip('.。') if an else ''
    if not txt:
        return []
    lang = 'zh' if RX['han'].search(txt) else 'en'
    out = []
    dead = x in sc.inert and not sc.P(x).get('_state_anatomy')
    for c in re.split(r'[;；]|。', txt):
        c = c.strip(' ,，')
        if not c:
            continue
        if dead and RX['live_' + lang].search(c):
            # a powered-off or dead body does not glow or breathe: the state wins over the live clause
            c = re.split(r',\s*(?=[^,]*' + RX['live_' + lang].pattern + ')' if lang == 'en' else r'，(?=[^，]*(?:' + RX['live_zh'].pattern + '))', c, 1)[0]
            if RX['live_' + lang].search(c):
                continue
        part = 'body'
        for p in ('head', 'leg', 'arm'):
            if RX[p + '_' + lang].search(c):
                part = p
                break
        m = RX['side_' + lang].search(c)
        side = None
        if m:
            side = {'左': 'left', '右': 'right'}.get(m.group(1), m.group(1).lower())
        out.append((owner_named(sc, x, c), part, side))
    return out


def appears_in(sc, b, A):
    """the people a shot shows, sharp or soft, at the frame's edge included: the shot's own person
    (in an insert only when it shows that person's hand); the partner whenever the frame holds them (an over-the-shoulder,
    a two-shot or a depth shot, a walk side by side, a medium or wider size, the person a POV looks at); anyone the thing
    that holds the frame names (a soft shoulder, a soft edge, a head against a chest); in a full or wide shot, everyone
    the beat's own words name."""
    cls = A['class']
    out = []
    if cls == 'insert' or b.size == 'insert':
        if b.insert_hand and b.insert_hand in sc.people:
            out.append(b.insert_hand)
        return out
    who, w = b.who, b['with']
    cands = [p for p in dict.fromkeys(sc.cast + sc.extras + [x for x in (who, w) if x]) if p in sc.people]
    if who and who in sc.people:
        out.append(who)
    if w and w in sc.people and w != who:
        if cls in ('shoulder', 'two', 'depth', 'side') or b.size in ('medium', 'full', 'wide') or (cls == 'pov' and b.target_person):
            out.append(w)
    # the soft shoulder, the soft edge or the near body that holds the frame
    for p in named_people(sc, b.held_by or '', cands):
        if p not in out:
            out.append(p)
    if b.size in ('full', 'wide') and cls != 'pov':
        for p in named_people(sc, (b.do_c or '') + ' ' + (b.do_z or ''), cands):
            if p not in out:
                out.append(p)
    blk = getattr(sc, 'blk', None)
    if blk and b.ts is not None:
        # nobody who is out of the place in this shot's window is in its frame
        pres = blk.present(b.ts, max(b.te, b.ts + 0.01))
        out = [p for p in out if p in pres or p not in blk.tags]
    return out


def animal_shows(sc, b, A, x):
    """An animal's body line: 3.5.1's scope, unchanged in 3.5.3 and 3.5.4 (the shot's own animal from chest size out, or in
    an insert of its own; the partner animal in a two-shot, depth or over-the-shoulder view, or at medium size or wider)."""
    shows = b.size in ('wide', 'full', 'medium', 'chest') or (x == b.who and b.size == 'insert' and b.insert_hand == x)
    if x != b.who and not (A['class'] in ('two', 'depth', 'shoulder') or b.size in ('wide', 'full', 'medium')):
        shows = False
    if A['class'] == 'back' and x == b.who:
        shows = True
    return shows


def interleave_do(do, cues, lang):
    """[the do, then the acting cue lines], or, when a timed event of the do falls after a timed acting act, one list in
    time order: the do's untimed opening clauses first, then the do's timed clauses and the cue lines by their seconds
    ("at 7 s she rises" before "at 7.8s she stands"). An untimed cue line keeps its place before the timed ones."""
    end = '。' if lang == 'zh' else '.'
    sep = '；' if lang == 'zh' else '; '
    cls = [c.strip() for c in re.split(r'\s*[;；]\s*', do.rstrip('.。')) if c.strip()]
    lead, rest, last_t = [], [], None
    for c in cls:
        t = AC.act_time(c)
        if t is None and last_t is None:
            lead.append(c)
        else:
            last_t = t if t is not None else last_t
            rest.append((last_t, c))
    ct = [AC.act_time(c) for c in cues]
    timed = [t for t in ct if t is not None]
    if not rest or not timed or max(t for t, _ in rest) <= min(timed):
        return [do.rstrip('.。') + end] + cues
    items = [(t, 0, j, c) for j, (t, c) in enumerate(rest)]
    prev = -1.0
    for j, (t, c) in enumerate(zip(ct, cues)):
        prev = t if t is not None else prev
        items.append((prev, 1, j, c))
    items.sort(key=lambda x: (x[0], x[1], x[2]))
    out = [sep.join(lead) + end] if lead else []
    run = []
    for t, kind, j, c in items:
        if kind == 0:
            run.append(c)
            continue
        if run:
            out.append(sep.join(run) + end)
            run = []
        out.append(c)
    if run:
        out.append(sep.join(run) + end)
    return out


def action_text(sc, b, V, face):
    L = lib()
    lang = sc.lang
    parts = []
    sep = '' if lang == 'zh' else ' '

    def word_time(word):
        for (sp, line, how), (a, e) in zip(b.lines, b.windows):
            idx = line.lower().find(word.lower())
            if idx >= 0:
                return int(round(a + (e - a) * idx / max(1, len(line))))
        return None
    ctx = dict(third=b.third, toward=b.toward, t=b.event_t or b.ts, word_time=word_time,
               frontal_ok=b.force.get('angle') in ('frontal', 'into_lens'), centre=b.centre)
    do = fix_text(sc, sc.T(b.get('do')), 'shot %d do' % (b.i + 1), ctx)
    do = fix_zh_chars(sc, do, 'shot %d do' % (b.i + 1))
    if b.shift_t and do:
        a0, a1 = b.shift_t
        for pat in ('%ss' % fmt_t(a0), '%.1fs' % a0, '%s s' % fmt_t(a0), '%s秒' % fmt_t(a0), '%.1f秒' % a0):
            if pat in do:
                new = do.replace(pat, ('%ss' if lang == 'en' or 's' in pat else '%s秒') % fmt_t(a1), 1)
                sc.fixes.append(('shot %d do' % (b.i + 1), 'F-TIMING', pat, '%s (inside the shot)' % fmt_t(a1)))
                do = new
                break
    b.do_events = do
    if do and 'F-LIMBS' not in sc.keep:
        do = limbs_fix(sc, b, do, 'shot %d do' % (b.i + 1), V)
    if sc.spec.get('quick') is True:
        # The user can lock a particular hand. Keep the author's wording in the action.
        do = sc.T(b.get('do')) or ''
    else:
        do = hand_rule(sc, b, do)
    b.do_final = do
    if do:
        parts.append(do.rstrip('.。') + ('。' if lang == 'zh' else '.'))
    n_do = len(parts)       # 2.0: the writer reads each part of the action on its own (b._w)
    # fights, bodies, projectiles
    if 'hit' in b.needs and b['with']:
        F = L['fight']
        P5 = L['v351']['pad']
        d = b.te - b.ts
        power = beat_power(sc, b)
        pad = beat_pad(sc, b)
        bn, exch, noun = blow_count(sc, b)     # the blows the beat's words give
        if bn:
            k = bn
        else:
            k = 1 if power == 'tap' else max(1, int(round(F['rate'] * d)))
        single = bn == 1 and not exch
        con = b.get('contact') if isinstance(b.get('contact'), dict) else {}
        BD = L['body']
        tc = contact_t(b)
        recv = contact_on(b)
        if recv not in sc.people:
            recv = b['with']
        attacker = b['with'] if recv == b.who else b.who
        end_t = sc.T(con.get('end'))
        cause = sc.T(con.get('cause'))
        if power == 'tap':
            # a light touch is not a blow
            parts.append(fill(T(P5['tap_line'], lang), who=sc.label(attacker), near=sc.label(recv),
                              part=sc.T(con.get('part')) or T(P5['tap_part'], lang), t=fmt_t(tc)))
            parts.append(sing_limbs(sc, recv, fill(T(P5['tap_contact'], lang), near=sc.label(recv),
                                                   end=end_t or T(P5['tap_end'], lang)), lang))
        elif pad and pad_weapon(sc, b, attacker):
            # the attacker's own pad is a thing that hits: one line naming the one who is hit
            BW = lib()['v40_auto']['blow']
            W_ = lib()['words']['pron']
            pos = W_.get(sc.P(attacker).get('pronoun') or 'they', W_['they'])['pos']
            parts.append(fill(T(BW['weapon'], lang), who=sc.label(attacker), near=sc.label(recv), pos=pos, t=fmt_t(tc),
                              part=sc.T(con.get('part')) or blow_part(sc, b, lang) or T(BW['parts']['shoulder'], lang)))
            if 'F-PAD' not in sc.keep:
                sc.fixes.append(('shot %d' % (b.i + 1), 'F-PAD', 'pad work with %s holding the pad' % attacker, BW['weapon_note']))
        elif pad:
            hold = pad_holder(sc, b, attacker) or recv
            parts.append(fill(T(P5['line'], lang), who=sc.label(attacker), holder=sc.label(hold), hand=sc.hand(hold), k=k, d=d))
            parts.append(sing_limbs(sc, hold, fill(T(P5['contact_full' if power == 'full' else 'contact'], lang),
                                                   cause=cause or fill(T(BD['cause_default'], lang), who=sc.label(attacker)),
                                                   t=fmt_t(tc), holder=sc.label(hold), hand=sc.hand(hold),
                                                   end=end_t or T(P5['end_default'], lang)), lang))
        elif wrestle_mode(sc):
            # 2.3.0: wrestling: grips, pulls and throws, never a blow; the reaction is the contact's own `end` (the
            # library's reaction of the throw), never the head-first chain of a struck body
            WR_ = lib()['wrestle']
            gd = sc.T(sc.place.get('ground')) or T(L['words']['floor'], lang)
            if not single:
                tg = own_part(sc, recv, sc.T(b.get('target')) or T(WR_['targets'], lang), lang)
                parts.append(fill(T(WR_['line'], lang), who=sc.label(attacker), near=sc.label(recv), targets=tg, k=k, d=d))
            parts.append(sing_limbs(sc, recv, fill(T(WR_['contact'], lang),
                              cause=cause or fill(T(WR_['cause_default'], lang), who=sc.label(attacker)),
                              t=fmt_t(tc), who=sc.label(attacker), near=sc.label(recv),
                              part=own_part(sc, recv, sc.T(con.get('part')) or T(WR_['part_default'], lang), lang),
                              end=end_t or fill(T(WR_['end_default'], lang), near=sc.label(recv)),
                              support=fill(T(WR_['support'], lang), ground=gd)), lang))
        elif single:
            # one blow is one contact: no fight line, no contact count, no fight law
            BW = lib()['v40_auto']['blow']
            nn = T(BW['nouns'][noun], lang)
            part = own_part(sc, recv, sc.T(con.get('part')) or blow_part(sc, b, lang) or T(BD['part_default'], lang), lang)
            parts.append(fill(T(BW['single'], lang), noun=nn, t=fmt_t(tc), who=sc.label(attacker), near=sc.label(recv), part=part))
            # 2.0.2: a seated, kneeling or lying pair is never "both still on their feet"
            end_single = T(BW['end_seated' if not_standing(sc, (attacker, recv), tc) else 'end_single'], lang)
            if power in ('tap', 'light'):
                # 2.0.2: a light blow on the arm or the back moves that limb, not the head
                limb = not blow_on_face(sc, b)
                parts.append(fill(T(BW['body_limb' if limb else 'body_light'], lang), noun=nn, t=fmt_t(tc), near=sc.label(recv),
                                  part=part, end=end_t or end_single))
            else:
                # the single line above already gives the contact and its second; the body line
                # keeps only the body law (it wrote "at 11s the contact lands on @ilona 's jaw" a second time)
                cs_ = lib()['v402t']['contact_single'] if not body_once(sc, b) else WR.lib()['v240_body']['contact_single']
                parts.append(sing_limbs(sc, recv, fill(T(cs_, lang),
                                  cause=cause or fill(T(BD['cause_default'], lang), who=sc.label(attacker)),
                                  t=fmt_t(tc), near=sc.label(recv), part=part,
                                  support=fill(T(stunt_pick(sc, 'support', BD['support']), lang), ground=sc.T(sc.place.get('ground')) or T(L['words']['floor'], lang)),
                                  end=end_t or end_single), lang))
        else:
            tg = own_part(sc, recv, sc.T(b.get('target')) or T(F['targets'], lang), lang)
            if on_swapped(sc, b):
                # 2.4.2: the frame is on the one the blows land on (force.on): the fight line still names the striker first
                parts.append(fill(T(F['line'], lang), who=sc.label(attacker), near=sc.label(recv), targets=tg, k=k, d=d))
            else:
                parts.append(fill(T(F['line'], lang), who=V['who'], near=V['near'], targets=tg, k=k, d=d))
            # 2.4.0: the head-shoulders-hips chain and the feet are the closing line's fight physics (said once for every
            # hit); each hit shot keeps its cause, its contact and its own end (`frame_words: "full"`: the 2.3.2 line)
            ct_ = BD['contact'] if not body_once(sc, b) else WR.lib()['v240_body']['contact']
            parts.append(sing_limbs(sc, recv, fill(T(ct_, lang),
                              cause=cause or fill(T(BD['cause_default'], lang), who=sc.label(attacker)),
                              t=fmt_t(tc), near=sc.label(recv), part=own_part(sc, recv, sc.T(con.get('part')) or T(BD['part_default'], lang), lang),
                              support=fill(T(stunt_pick(sc, 'support', BD['support']), lang), ground=sc.T(sc.place.get('ground')) or T(L['words']['floor'], lang)),
                              end=end_t or T(BD['end_default'], lang)), lang))
    if b.type == 'hit' or isinstance(b.get('contact'), dict):
        rcv = contact_on(b)
        if rcv in sc.people:
            parts[:] = [owner_once(x, sc.label(rcv), lang) if isinstance(x, str) else x for x in parts]
    pj = b.get('throw')
    if isinstance(pj, dict):
        BD = L['body']
        sp = pj.get('spins', 1)
        sk = str(sp) if str(sp) in BD['spins'] else 'n'
        spins = fill(T(BD['spins'][sk], lang), n=sp)
        to = sc.label(pj.get('to')) if pj.get('to') else ''
        end = pj.get('end', 'catch')
        arrive = fill(T(BD['arrive_' + (end if end in ('catch', 'hit', 'ground') else 'catch')], lang), to=to,
                      ground=sc.T(sc.place.get('ground')) or T(L['words']['floor'], lang))
        th = sc.label(pj.get('thing')) if pj.get('thing') in sc.things else sc.T(pj.get('thing')) or V['thing']
        parts.append(fill(T(BD['projectile'], lang), thing=th, who=sc.label(pj.get('from') or b.who),
                          t0=fmt_t(pj.get('t0', b.ts)), t1=fmt_t(pj.get('t1', b.te - 1)), spins=spins, arrive=arrive))
    # do -> the acting cue (the actor's task, the timed turn, leak and lands,
    # then the listener's task) -> the lines in their official form -> MOVE (its own line after ACTION). The task and
    # its cause never come after a quote. acting.types, acting.listener, acting.peak and acting.eyes are gone.
    A = dict(L['angles'], **L['angles_forced'])[b.angle]
    b._w = {'phys': list(parts[n_do:]), 'pre': [], 'post': [], 'busy': [], 'lines': [], 'body': [], 'far': [], 'end': ''}
    ACL = L['acting']
    W3 = L['v353']
    av = getattr(sc, 'av', None)
    vb = av['beats'][b.i] if av and b.i < len(av['beats']) else None
    frame = {}
    for p in frame_present(sc, b, A):
        blk = sc.blk
        frame[p] = blk.sees(b.setup, p, blk_mid(sc, b, p)) if blk and p in blk.tags and b.setup in blk.setups else None
    cue_lines, cued = [], set()
    if b.who in sc.inert:
        # no acting, breathing or listening cue for a dead, unconscious or powered-off person
        cue_lines.append(fill(T(W3['inert']['line'], lang), who=V['who'], obj=sc.pron(b.who, 'obj')))
        b._w['pre'].append(cue_lines[-1])
    b._w['frame'], b._w['vb'], b._w['pov'] = frame, vb, A['class'] == 'pov'
    if vb is not None and A['class'] != 'pov':
        cue_lines += [sing_limbs(sc, vb.get('actor'), x, lang) for x in AC.shot_cue(vb, frame, b.size, lang)]
        cued = {e['who'] for e in vb.get('listeners') or [] if e['who'] in frame}
        if vb.get('lands') and vb.get('target') in frame:
            cued.add(vb['target'])
        actor_ = vb.get('actor', vb.get('who'))
        if on_swapped(sc, b) and actor_ and actor_ not in frame and canon(b.get('by')):
            # 2.4.2: the frame is turned to another face (force.on): the actor's own act (`by`) is not drawn, and the
            # report says so (a NOTE; the act prints in a shot that frames the actor)
            nt = ('shot %d' % (b.i + 1), 'F-ON', '`by` %s' % canon(b.get('by'))[:70],
                  'not printed: the frame is on %s (%s) and %s is out of it; force.on %s prints it' % (
                      frame_on(sc, b), 'force.on' if b.get('_on') else 'the fight default for a close blow', actor_, actor_))
            if nt not in sc.fixes:
                sc.fixes.append(nt)
    if face and A['class'] not in ('back', 'pov') and b.who in sc.people and sc.is_animal(b.who) and b.who not in sc.inert \
            and not on_swapped(sc, b):
        # an animal plays with its head, ears, nostrils, tail and weight, never a human face
        cue_lines.append(animal_cue(sc, b, V))
        if b.size in ('close', 'tight'):
            cue_lines.append(animal_eyes_line(sc, b.who, lang))
        if cue_lines and not cue_lines[-1]:
            cue_lines.pop()
            b._w['post'] += cue_lines[-1:]
        else:
            b._w['post'] += cue_lines[-2:] if b.size in ('close', 'tight') else cue_lines[-1:]
    elif face and A['class'] not in ('back', 'pov') and b.type in ('hit', 'chase') and b.who in sc.people and b.who not in sc.inert \
            and not on_swapped(sc, b):
        # (2.4.2: a frame turned to the one the blow lands on (force.on) shows that face, not the striker's effort)
        # the effort face climbs its ladder, one rung per action face shot, up to the rung of the blow's
        # power; 4.0: its own sentence, no teeth on any rung, a chase ladder of its own
        EF = ACL['effort']
        power = beat_power(sc, b) if b.type == 'hit' else None
        P5 = L['v351']['pad']
        cap = P5['power_rung'].get(power, 2 if (b.type == 'hit' and beat_pad(sc, b)) else 3)
        rung = min(getattr(sc, 'effort_rung', -1) + 1, cap)
        if (b.get('peak') or (sc.turn is not None and b.i == sc.turn)) and cap >= 3:
            rung = 4
        if getattr(sc, 'effort_down', False):
            rung = 5
            sc.effort_down = False
        sc.effort_rung = min(rung, 3) if rung == 5 else rung
        cues = T((EF['chase'] if b.type == 'chase' else EF['rungs'])[rung], lang)
        if b.type == 'chase' and re.search(r'fear|panic|flee|terror|恐|怕|逃', T(b.get('feel'), 'en') + T(b.get('feel'), 'zh'), re.I):
            cues = T(EF['fear'], lang)
        con = b.get('contact') if isinstance(b.get('contact'), dict) else {}
        if re.search(r'ground|gravel|floor|on his back|on her back|倒地|地上', T(con.get('end'), 'en') + T(con.get('end'), 'zh')):
            sc.effort_down = True
        cue_lines.append(sing_limbs(sc, b.who, fill(T(lib()['v40_int']['effort_line'], lang), who=V['who'], cues=cues), lang))
        b._w['post'].append(cue_lines[-1])
    cues_ = [c for c in cue_lines if c]
    if do and cues_ and len(parts) == 1 and parts[0] == do.rstrip('.。') + ('。' if lang == 'zh' else '.'):
        parts = interleave_do(do, cues_, lang)      # the do's timed events and the acting events in time order
    else:
        parts += cues_
    b._w['busy'] = busy_lines(sc, b, A, frame, cued, vb)
    parts += b._w['busy']      # world alive, every background person busy
    # the lines, in the official form, each written once
    D = L['delivery']
    speakers = []
    cut_off = False
    for k, ((sp, line, how), (a, e), vo) in enumerate(zip(b.lines, b.windows, b.line_vo or [False] * len(b.lines))):
        lg = line_lang(sc, sp, line)
        lgw = lg if lang == 'en' else D['languages'].get(lg, lg)
        if R6.speech():
            # the line anchored by number and seconds, no delivery words (the delivery is in LINES)
            parts.append(R6.anchor(sc, b, k, sp, line, a, e, vo))
            vl_ = (getattr(sc, 'av_line', None) or {}).get((b.i, k))
            b._w['lines'].append({'sp': sp, 'line': line, 'how': (AC.delivery(vb, vl_, lang) if vl_ is not None else sc.T(how)) or '',
                                  'a': a, 'e': e, 'vo': bool(vo), 'lang': lg})
            if not vo:
                speakers.append(sp)
            continue
        if vo:
            # a voice-over: heard over the picture, no "says", no mouth, no listener line
            parts.append(vo_text(sc, 'action', sp, line, how, a, e, lgw))
            b._w['lines'].append({'sp': sp, 'line': line, 'how': sc.T(how) if how else '', 'a': a, 'e': e, 'vo': True, 'lang': lg})
            continue
        vl = (getattr(sc, 'av_line', None) or {}).get((b.i, k))
        if vl is not None:
            hw = AC.delivery(vb, vl, lang)          # the line's own how; a peak gets only its own
        else:
            hw = sc.T(how) or type_how(sc, b, sp, lang)
        tpl = D['line'] if hw else lib()['v40_int']['line_plain']
        if lang == 'zh' and hw and re.search(r'说(?:$|[，、])', hw.rstrip('。，')):
            tpl = D['line_how_says']        # "@johnny 平平地对着门说：", never "对着门说，@johnny 说"
            hw = hw.rstrip('。，')
        parts.append(fill(T(tpl, lang), a=a, b=e, lang=lgw, how=hw, who=speaker_label(sc, sp), line=line, lb='{',
                          rb='}' + (D['end_zh']['zh'] if lang == 'zh' else '')))
        b._w['lines'].append({'sp': sp, 'line': line, 'how': hw, 'a': a, 'e': e, 'vo': False, 'lang': lg})
        speakers.append(sp)
        cut_off = bool(re.search(r'(?:-|–|—|―)\s*["”’]?\s*$', line or ''))
    shut = re.compile(r"\bmouth (?:closed|closes|shut|shuts)\b|\blips (?:close|closed|together|pressed|shut)\b|闭上嘴|嘴(?:闭|合)", re.I)
    if speakers and not cut_off and speakers[-1] == b.who and any(shut.search(canon(v) + ' ' + T(v, 'zh')) for v in
                                                                     (b.get('face'), b.lines[-1][2] if b.lines else None) if v):
        cut_off = True      # the writer's face or delivery already closes the mouth: said once
    if speakers and not cut_off:
        # a line cut off on a dash keeps the mouth open on the next word: no "closes cleanly" after it
        parts.append(fill(T(ACL['closes'], lang), who=speaker_label(sc, speakers[-1])))
        for x in [b.who, b['with']]:
            if x and x not in speakers and x not in sc.inert and sc.is_animal(x) and (x in frame or not frame):
                # an animal listens with its ears, never "mouth naturally closed"
                parts.append(fill(T(lib()['v40_auto']['animal']['listener'], lang), who=sc.label(x), toward=sc.label(speakers[-1])))
        # lines are cut on the listener: with no reaction shot after it, the reaction stays in the frame (unless the cue
        # already gave that person a listener task)
        if b.reaction_in_frame and A_cls(b) in ('two', 'depth', 'side') and b['with'] not in sc.inert and b['with'] not in cued \
                and in_frame(sc, b, b['with'], A) is not False:     # only a reaction the frame holds
            parts.append(fill(T(L['split']['held'], lang), near=V['near']) + ('。' if lang == 'zh' else '.'))
    # special anatomy: 3.5.4 (3.5.3 dropped the stump line from the shots where Teo stood soft at the frame edge,
    # and he grew a second arm in 2 of 2 takes) the whole line in EVERY shot where the person appears, blurred and
    # edge-of-frame shots included, as in 3.5.1. The D1 fixes stay: the line names its owner in every clause, stands as its
    # own sentence (never inside a clause about another person), and a state (OFF, wounded) replaces it (Scene).
    # An animal keeps 3.5.1's scope.
    ppl = [] if 'F-ANATOMY' in sc.keep else [x for x in frame_present(sc, b, A) if not sc.is_animal(x)]    # 4.0.2 (P)
    ani = [] if 'F-ANATOMY' in sc.keep else [x for x in (b.who, b['with']) if x and sc.is_animal(x) and animal_shows(sc, b, A, x)]
    for x in [x for x in dict.fromkeys([b.who, b['with']] + ppl) if x and (x in ppl or x in ani)]:
        if sc.is_animal(x):
            an = animal_anatomy(sc, x)
            parts.append(fill(T(L['format']['body'], lang), text=sc.label(x) + (' — ' if lang == 'en' else '的身体：') + sc.T(an).rstrip('.。')) + ('。' if lang == 'zh' else '.'))
            b._w['body'].append(parts[-1])
            sc.anatomy_shots.setdefault(x, []).append(b.i + 1)
            continue
        P = sc.P(x)
        if not P.get('anatomy') and not P.get('staging'):
            continue
        far = b.size in ('wide', 'full') or A['class'] == 'back' or (x != b.who and A['class'] in ('shoulder', 'depth'))
        src = P.get('anatomy_far') if (far and P.get('anatomy_far')) else P.get('anatomy')
        keep = [c for c, part, side in anatomy_clauses(sc, x, src)]
        if P.get('staging'):
            keep.append(owner_named(sc, x, sc.T(P['staging']).rstrip('.。')))
        if keep:
            parts.append(fill(T(L['format']['body'], lang), text=sc.label(x) + (' — ' if lang == 'en' else '的身体：') +
                              ('; ' if lang == 'en' else '；').join(keep)) + ('。' if lang == 'zh' else '.'))
            b._w['body'].append(parts[-1])
            sc.anatomy_shots.setdefault(x, []).append(b.i + 1)
    # far figures (the visibility contract)
    FA = L['far']
    if sc.far and lib()['angles'].get(b.angle, {}).get('class') not in ('insert',) and b.angle not in ('top_down',):
        for f in sc.far:
            shots = f.get('shots')
            if shots and (b.i + 1) not in shots:
                continue
            partner_edge = b['with'] and (b.held_by or '').startswith(sc.label(b['with']))
            zone = f.get('zone') if f.get('zone') in ('left', 'right') else (b.third if partner_edge else b.other)
            if sc.weather:
                wk = weather_kind(sc)
                patch = fill(T(FA['patch_weather'], lang), noun=T(wk.get('veil') or wk['noun'], lang))
            else:
                patch = T(FA['patch_default'], lang)
            parts.append(fill(T(FA['line'], lang), who=sc.label(f['who']), zone=side_word(zone, lang),
                              size=f.get('size', 3), patch=sc.T(f.get('patch')) or patch,
                              obj=sc.pron(f['who'], 'obj'), task=sc.T(f.get('task')) or T(FA['task_default'], lang)))
            b._w['far'].append(parts[-1])
    # prop states in this window
    ST = L['states']
    for key, pv in sc.props.items():
        rows = pv.get('states') if isinstance(pv, dict) else None
        if not rows:
            continue
        hd = holder(sc, key, b.i, at_end=False)
        if not (b.thing_key == key or (hd and hd == b.who)):
            continue
        cells = []
        for j, r in enumerate(rows):
            if len(r) >= 3 and r[1] <= b.ts < r[2]:
                stw, whw = state_words(sc, key, j, r)
                cells.append(fill(T(ST['shot' if stw else 'shot_where'], lang), tag=sc.label(key), state=stw, where=whw))
            elif len(r) >= 3 and isinstance(r[1], (int, float)) and b.ts < r[1] < b.te - 0.05 and cells:
                # a change inside the shot (a hand-over at its own second) prints with its second, after the start state
                stw, whw = state_words(sc, key, j, r)
                cells.append(fill(T(ST['shot_from' if stw else 'shot_from_where'], lang), t=fmt_t(r[1]), state=stw, where=whw))
        if cells:
            parts.append(('；' if lang == 'zh' else '; ').join(cells) + ('。' if lang == 'zh' else '.'))
    # the end state of the shot
    if b.last and sc.spec.get('end'):
        end = fix_text(sc, retime_text(sc, sc.T(sc.spec.get('end')), None, 'end'), 'end', ctx)     # resolved seconds
        end = fix_zh_chars(sc, end, 'end')
        parts.append(fill(T(L['format']['last'], lang), end=end.rstrip('.。')))
        b['_ends'] = end.rstrip('.。')
        b._w['end'] = end.rstrip('.。')
    elif b.get('end'):
        e = fix_text(sc, retime_text(sc, sc.T(b.get('end')), b.i, 'shot %d end' % (b.i + 1)), 'shot %d end' % (b.i + 1), ctx)
        parts.append(fill(T(L['format']['ends'], lang), ends=e.rstrip('.。')))
        b['_ends'] = e.rstrip('.。')
    else:
        F = L['format']
        e = fill(T(F['end_pos'] if not b.centre else lib()['fixes']['F-CENTRE']['asked']['end_pos'], lang),
                 who=V['thing'] if A['class'] == 'insert' else (V['who'] if A['class'] != 'pov' else V['target']), third=V['third'])
        if b['with'] and A['class'] in ('shoulder', 'depth', 'two'):
            e += fill(T(F['end_near'], lang), near=V['near'], mass=V['mass'])
        held = ''
        for key, pv in sc.props.items():
            hd = holder(sc, key, b.i)
            if b.get('free_insert') and b.thing_key == key:
                continue
            if hd and hd == b.who and (b.thing_key == key or b.size in ('medium', 'chest', 'insert')):
                pl_ = prop_place(sc, key, b.te - 0.01)
                if pl_:
                    held += fill(T(lib()['v40_auto']['props']['end_place'], lang), tag=sc.label(key), where=pl_)   # 4.0 B37
                else:
                    held += fill(T(F['end_prop'], lang), tag=sc.label(key), who=sc.label(hd), hand=sc.hand(hd))
        # the pin already holds the position for the entire shot; an end state adds what changed
        b['_ends'] = e + held
        if held or b.last:
            parts.append(fill(T(F['ends'], lang), ends=e + held))
    # an empty part (a do with no words) prints nothing, never its
    # lone full stop; a part that opens on a sentence end loses it
    parts = [re.sub(r'^[\s。．.，,；;：:、]+', '', p) if isinstance(p, str) else p for p in parts]
    parts = [p for p in parts if p and p.strip(' \t。．.，,；;：:、')]
    if lang == 'en':
        parts = [p[0].upper() + p[1:] if (p and i and p[0].islower() and not p.startswith('@')) else p for i, p in enumerate(parts)]
    return T(L['format']['action'], lang) + sep.join(p for p in parts if p)


# ---------------------------------------------------------------- the blocks around the shots

def first_appearance(sc, beats):
    seen = []
    for b in beats:
        for x in (b.who, b['with']):
            if x and x in sc.people and x not in seen:
                seen.append(x)
        for f in sc.far:
            if f['who'] not in seen:
                seen.append(f['who'])
    for x in sc.cast + sc.extras:
        if x not in seen:
            seen.append(x)
    return seen


def ref_order(sc, beats):
    """the references in
    one order for the whole film: the bible's people order, then the spec's own people in cast order."""
    present = first_appearance(sc, beats)
    bible_order = sc.spec.get('_project_order') or list((sc.bible.get('people') or {}).keys())
    rank = {p: i for i, p in enumerate(bible_order)}
    cast_rank = {p: i for i, p in enumerate(sc.cast + sc.extras + [f['who'] for f in sc.far])}
    return sorted(present, key=lambda p: (0, rank[p]) if p in rank else (1, cast_rank.get(p, 999), present.index(p)))


AGE_EN_ANY = re.compile(r"\b(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:-(?:one|two|three|four|five|six|seven|eight|"
                        r"nine))?\b|\b\d{2}(?=[- ]year|\b(?!\s*(?:s\b|cm|m\b|metres|%)))", re.I)
AGE_ZH_ANY = re.compile(r'(?<![一二三四五六七八九十\d])(?<!老了)(?<!大了)(?<!小了)(?<!轻了)(?<!过了)(?:[一二三四五六七八九十]{1,4}|\d{2})(?=岁)')


def _age_in(text, zh):
    if not isinstance(text, str) or not text:
        return None
    if zh:
        m = AGE_ZH_ANY.search(text)
    else:
        m = re.search(r"\b(?:about|around|aged|of|now|some)\s+(" + AGE_EN_ANY.pattern + r")", text, re.I) or \
            re.search(r"(" + AGE_EN_ANY.pattern + r")[- ]years?[- ]old\b", text, re.I)
    if not m:
        return None
    return m.group(0) if zh else m.group(1)


def state_person(sc, p):
    """the person as the part shows them: a state the part uses (spec `state`) may carry its own
    `ref`, `anchor` and `age`; without them the state's age (its `age`, else the age its text names: "about sixty-three",
    六十三岁) replaces the base age the identity texts name ("a heavy-set man of forty-eight" -> sixty-three), and the
    state's text is the last word of the full ref. Without a state: the bible person as written."""
    P = sc.P(p)
    st = ((getattr(sc, 'spec', None) or {}).get('state') or {}).get(p)
    S_ = (P.get('states') or {}).get(st) if st else None
    if not isinstance(S_, dict):
        return P
    P2 = dict(P)
    for k in ('ref', 'anchor', 'age'):
        if S_.get(k):
            P2[k] = S_[k]
    txt = S_.get('text')
    for lang, zh in (('en', False), ('zh', True)):
        new = _age_in(T(S_.get('age'), lang), zh) if S_.get('age') else None
        new = new or _age_in(T(txt, lang), zh)
        if not new:
            continue
        for k in ('anchor', 'ref', 'age'):
            if S_.get(k):
                continue        # the state's own text stands as written
            v = P2.get(k)
            if isinstance(v, dict):
                cur = v.get(lang) or ''
            elif isinstance(v, str) and bool(RX['han'].search(v)) == zh:
                cur = v
            else:
                continue
            if k == 'age':
                mm = (AGE_ZH_ANY if zh else AGE_EN_ANY).search(cur)
                old = mm.group(0) if mm else None
            else:
                old = _age_in(cur, zh)
            if old and old != new:
                rep = cur.replace(old, new, 1)
                P2[k] = dict(v, **{lang: rep}) if isinstance(v, dict) else rep
    P2['_state_text'] = txt if not S_.get('ref') else None
    return P2


def ref_anchor(sc, p):
    """the REFERENCES line of a person carries a short identity anchor — the bible's
    `anchor`, else the first ~25 words of `ref` (Chinese: ~40 characters), cut at a clause boundary; the full `ref` moves
    to REFERENCE DETAIL in the tail (moved, never cut). Face and pass modes keep the whole ref."""
    P = state_person(sc, p)     # the state the part uses (its age, its own ref)
    full = sc.T(P.get('ref'))
    if not full and (P.get('kind') in ('group', 'stranger') or not p.startswith('@')):
        full = sc.T(P.get('design')) or sc.T(P.get('anchor'))     # a group's own description
    if not full or sc.mode != 'scene':
        return full
    if not hasattr(sc, 'ref_detail'):
        sc.ref_detail = {}
    anc = sc.T(P.get('anchor'))
    stx = sc.T(P.get('_state_text')) if P.get('_state_text') else ''
    if stx and (sc.lang != 'zh' or RX['han'].search(stx)):
        # the full appearance ends on the state the part shows (the cut hair, the white beard)
        full = full.rstrip('.。;；') + ('；现在' if sc.lang == 'zh' else '; now ') + stx.rstrip('.。')
    if not anc:
        if sc.lang == 'zh' or RX['han'].search(full):
            if len(full) <= 40:
                return full
            cut = max(full.rfind(c, 0, 40) for c in '，；、。,;')
            anc = full[:cut] if cut >= 15 else full[:40]
        else:
            ws = full.split()
            if len(ws) <= 25:
                return full
            head = ' '.join(ws[:25])
            cut = max(head.rfind(','), head.rfind(';'))
            anc = head[:cut] if cut >= len(' '.join(ws[:12])) else head
    anc = anc.strip().rstrip(',;，；、.。')
    if anc != full.strip().rstrip('.。'):
        sc.ref_detail[p] = full
    return anc


def ref_detail_block(sc):
    """TAIL: the full appearance of each person whose REFERENCES line carries a short anchor."""
    d = getattr(sc, 'ref_detail', None) or {}
    if not d:
        return ''
    W4 = lib()['v40_int']
    out = [T(W4['detail_title'], sc.lang)]
    for p, full in d.items():
        out.append(fill(T(W4['detail_item'], sc.lang), tag=sc.label(p), ref=full.rstrip('.。') + ('。' if sc.lang == 'zh' else '.')))
    return '\n'.join(out)


def task_block(sc, beats, goal_text, count_line):
    """HEAD: TASK — genre and place, who (the people count), what happens and how it ends, the shot count, the rule of the
    lines. The goal sentence is GOAL's; the count is the LOCKS count line (a deliberate head copy)."""
    W4 = lib()['v40_int']
    lang = sc.lang
    g = re.sub(r'^GOAL —\s*', '', goal_text).strip()
    n = len(beats)
    shots = T(W4['task_one'], lang) if n == 1 else fill(T(W4['task_shots'], lang), n=n)
    has_lines = any(onscreen_speakers(b) for b in beats) or any(any(b.line_vo or []) for b in beats)
    sep = ' ' if lang == 'en' else ''
    people = (count_line.strip() + sep) if count_line else ''
    return fill(T(W4['task'], lang), goal=g + ('' if lang == 'zh' else ''), people=people, shots=shots,
                lines=T(W4['task_lines'], lang) if has_lines else '').replace('  ', ' ')


def est_tokens(text):
    """The head audit's token estimate: Chinese Han characters / 1.3 + the rest / 4."""
    han = len(RX['han'].findall(text))
    return han / 1.3 + (len(text) - han) / 4.0


def shot_row(sc, b, compact=False):
    """A SHOT LIST row (layout A) or the first line of a shot (layout B): labels first — size, angle, set-up, WHERE
    short, the line numbers, what the actor plays, the move, the end of the shot. compact: labels only (no prose)."""
    L = lib()
    W4 = L['v40_int']
    LB = W4['labels']
    lang = sc.lang
    ANG = dict(L['angles'], **L['angles_forced'])
    size = T(LB['sizes'].get(b.size) or {'en': str(b.size), 'zh': str(b.size)}, lang)
    if lang == 'zh' and b.size in ('close', 'tight') and close_word_mode(sc.spec) == 'texie':
        size = '特写' if b.size == 'close' else '大特写'     # 2.4.3: close_word texie
    angle = T(LB['angles'].get(b.angle) or {'en': str(b.angle).replace('_', ' '), 'zh': str(b.angle)}, lang)
    if b.angle == 'opener':
        angle = opener_label(sc, b)
    segs = [fill(T(W4['row'], lang), n=b.i + 1, a=fmt_t(b.ts), b=fmt_t(b.te), size=size, angle=angle, s=b.setup or '-')]
    if sc.blk and b.setup in sc.blk.setups and b.angle in ANG:
        wh = where_text(sc, b, ANG[b.angle], row=2 if compact else 1)
        if wh:
            segs.append(wh.rstrip('.。'))
    av = getattr(sc, 'av', None)
    if av:
        ns = [ln['n'] for ln in av['lines'] if (b.i + 1 in (ln.get('shots') or []) if ln.get('vo') else ln.get('shot') == b.i + 1)]
        if ns:
            segs.append(fill(T(W4['row_line' if len(ns) == 1 else 'row_lines'], lang), ns=('、' if lang == 'zh' else ', ').join(map(str, ns))))
        vb = av['beats'][b.i] if b.i < len(av['beats']) else None
        if vb:
            if compact:
                # the compact row keeps who plays to whom and the shot's key act with its second (the act carries the
                # shot: without it the model merged two shots into one)
                who, to = vb.get('actor', vb.get('who')), vb.get('target', vb.get('to'))
                ka = AC.row_key_act(vb, lang)
                if who and to and (vb.get('by') or vb.get('wants') or ka):
                    segs.append(fill(T(W4['row_pair'], lang), who=who, to=to) + ((': ' if lang == 'en' else '：') + ka if ka else ''))
                elif who and ka:
                    segs.append(who + (': ' if lang == 'en' else '：') + ka)
            else:
                pl = AC.row_plays(vb, lang)
                if pl:
                    segs.append(pl.rstrip('.。'))
    mv = LB['moves'].get(b.move) or LB['move_default']
    if R6.camera() and sc.mode == 'scene':
        segs.append(fill(T(W4['row_move'], lang), move=R6.camera_label(sc, b)))     # the standard term first
    else:
        segs.append(fill(T(W4['row_move'], lang), move=T(mv, lang)))
    if not compact and b.get('_ends') and b.angle != 'opener':
        segs.append(fill(T(W4['row_ends'], lang), ends=b['_ends'].rstrip('.。')))
    return T(W4['row_sep'], lang).join(x for x in segs if x)


def opener_label(sc, b):
    """the opener's label says who is in view at their spot, who hides, who comes in during it and who is
    not in the place yet."""
    OD = lib()['v401']['opener']
    lang = sc.lang
    blk = sc.blk
    if not blk:
        return T(lib()['v40_int']['labels']['angles']['opener'], lang)
    ts, te = float(b.ts), max(float(b.te), float(b.ts) + 0.01)
    js = T(OD['list_sep'], lang)
    ppl = [p for p in blk.tags if p not in blk.groups] + [p for p in blk.tags if p in blk.groups]
    order = [p for p in (b.get('order') or []) if p in ppl]
    at0 = [p for p in ppl if blk.at(p, ts)['present']]
    inview = [p for p in order if p in at0] + [p for p in at0 if p not in order]
    try:
        m = shot_modes(sc, b)
    except (KeyError, AttributeError, TypeError):
        m = None        # a hand-built shot with no partner or set-up fields: the 4.0.1 label
    if m:
        # the label names at their spots only the people the frame holds (WHERE says the rest)
        inview = [p for p in inview if m.get(p) in ('subject', 'sharp', 'soft', 'hidden')]
    hidden = [p for p in inview if blk.hide_mark(p, ts)]
    inview = [p for p in inview if p not in hidden]
    enters = [p for p in blk.present(ts, te) if p not in at0]
    off = [p for p in ppl if p not in at0 and p not in enters]
    segs = [fill(T(OD['row' if len(inview) > 1 else 'row_one'], lang), inview=js.join(sc.label(p) for p in inview))] if inview else []
    if hidden:
        segs.append(fill(T(OD['row_hidden'], lang), who=js.join(sc.label(p) for p in hidden)))
    if enters:
        segs.append(fill(T(OD['row_enters'], lang), who=js.join(sc.label(p) for p in enters)))
    if not inview and not hidden and not enters:
        segs.insert(0, T(OD['row_none'], lang))
    return T(OD['row_sep'], lang).join(segs)


def refs_block(sc, beats):
    L = lib()
    lang = sc.lang
    R = L['refs']
    lines, attach = [T(L['format']['refs'], lang)], []
    people = ref_order(sc, beats)
    state = sc.spec.get('state') or {}
    costume = sc.spec.get('costume') or {}
    shared = shared_sheets(sc, people)
    for p in people:
        P = sc.P(p)
        nm = sc.name(p)
        if (P.get('kind') == 'group' and not P.get('sheet')) or (not p.startswith('@') and not P.get('sheet')) or words_stranger(sc, p):
            key = 'group' if P.get('kind') == 'group' else 'design'
            if not P.get('design') and p in [f['who'] for f in sc.far]:
                continue    # a far figure with no design has no reference line ("The sentries = . Tag: …")
            design = fix_text(sc, sc.T(P.get('design') or P.get('anchor')), 'bible %s design' % p, {}, codes=('F-CENTRE', 'F-THING', 'F-SIMILE', 'F-EYES'))
            if key == 'group' and (counted_group(sc, p) or not design.strip()):
                # a counted group is "exactly N", and a group with no design prints no "=" slot
                key2 = 'refs_group_exact' if design.strip() else 'refs_group_nodesign'
                mb = group_member(sc, p)
                lines.append(fill(T(lib()['p402'][key2], lang), name=nm, design=design.rstrip('.。'), tag=sc.label(p),
                                  count=num_word(people_count(sc, p)[0], lang) if counted_group(sc, p) else P.get('count', 20),
                                  speaks=fill(T(lib()['p402']['refs_group_speaker'], lang), member=mb) if mb else ''))
                continue
            lines.append(fill(T(R[key], lang), name=nm, design=design.rstrip('.。') + ('。' if lang == 'zh' and key == 'design' else ('.' if key == 'design' else '')),
                              tag=sc.label(p), count=P.get('count', 20)))
            continue
        st = state.get(p)
        sts = P.get('states') or {}
        cs = costume.get(p)
        cos = P.get('costumes') or {}
        if st and st in sts:
            S = sts[st]
            tag = S.get('sheet') or (p + '_' + st)
            # the state line carries the identity: the face, body and costume of the person, the ref, now the state
            ref = ref_anchor(sc, p)
            stx = sc.T(S.get('text') or st).rstrip('.。')
            if lang == 'zh' and not RX['han'].search(stx):
                # an English state key is never printed in Chinese ("现在lathered")
                sc.zh_missing.append(('bible %s states.%s.text' % (p, st), stx))
            lines.append(fill(T(R['state' if (lang != 'zh' or RX['han'].search(stx)) else 'state_notext'], lang), tag=tag, name=nm,
                              state=stx, ref=((', ' + ref) if lang == 'en' else ('（' + ref + '）')) if ref else ''))
            attach.append((tag, 'state', '%s in the state "%s"' % (en_name(sc, p), st)))
        elif cs and cs in cos:
            C = cos[cs]
            tag = C.get('sheet') or (p + '_' + cs)
            ref = ref_anchor(sc, p)     # the wardrobe line carries the identity too
            ctx_ = sc.T(C.get('text') or cs)
            if lang == 'zh' and not RX['han'].search(ctx_):
                sc.zh_missing.append(('bible %s costumes.%s.text' % (p, cs), ctx_))      # never "服装：coat"
            lines.append(fill(T(R['wardrobe' if (lang != 'zh' or RX['han'].search(ctx_)) else 'wardrobe_notext'], lang), tag=tag,
                              name=nm, costume=ctx_, ref=((', ' + ref) if lang == 'en' else ('（' + ref + '）')) if ref else ''))
            attach.append((tag, 'wardrobe', '%s in the costume "%s"' % (en_name(sc, p), cs)))
        else:
            tag = P.get('sheet') or p
            ref = ref_anchor(sc, p)
            if tag in shared:
                # a thing drawn on this person's own sheet (the tape measure round Samuel's
                # neck) is named here, never attached a second time as a prop
                sh_ = fill(T(lib()['p402']['refs_shared'], lang), things=shared_text(sc, shared[tag]))
                ref = (ref + ('; ' if lang == 'en' else '；') + sh_) if ref else sh_
            mb = group_member(sc, p)
            if mb:
                # the group's line has a face: REFERENCES says which member speaks
                sp_ = fill(T(lib()['p402']['refs_group_speaker'], lang), member=mb)
                ref = (ref + sp_) if ref else sp_.lstrip('; ；')
            many = people_count(sc, p)[0]      # a tag of several people (a group may carry a sheet)
            again = tag in [a[0] for a in attach] and p != tag and p.startswith('@')
            if again:
                # a second being drawn from a sheet already attached (two ewes from @ewe) keeps its own tag
                # and is attached once
                sm = fill(T(lib()['p402']['refs_same_sheet'], lang), sheet=tag)
                ref = (ref + ('; ' if lang == 'en' else '；') + sm) if ref else sm
            tpl = lib()['v40_auto']['animal']['identity'] if sc.is_animal(p) else (lib()['v40_auto']['count']['identity'] if many > 1 else R['identity'])
            line = fill(T(tpl, lang), tag=p if again else tag, name=nm, count=num_word(many, lang),
                        ref=((', ' + ref) if lang == 'en' else ('（' + ref + '）')) if ref else '', obj=sc.pron(p, 'obj'))
            lines.append(line)
            if not again:
                attach.append((tag, 'identity', 'the character sheet of %s' % en_name(sc, p)))
    # several props drawn on one sheet (two candles) attach that sheet once, with the summed count
    sheet_count = {}
    for key in sc.props:
        th = sc.things.get(key) or {}
        if th.get('sheet'):
            sheet_count[th['sheet']] = sheet_count.get(th['sheet'], 0) + (th.get('count') or 1)
    sheets_done = set(shared)
    if sc.place.get('card'):
        sheets_done.add(sc.place['card'])     # a prop drawn on the place card is named on the card's own line, attached once
    person_tags = {a[0] for a in attach}
    for key, pv in sorted(sc.props.items(), key=lambda kv: kv[0]):
        th = sc.things.get(key) or {}
        if th.get('sheet') and th['sheet'] in sheets_done:
            continue
        if th.get('sheet') and th['sheet'] in person_tags:
            # a thing drawn on a person's state or costume sheet (the wet coat on @max_wet) is named on that sheet,
            # never attached a second time as a prop
            sheets_done.add(th['sheet'])
            ks = [k for k in sorted(sc.props) if (sc.things.get(k) or {}).get('sheet') == th['sheet']]
            lines.append(th['sheet'] + (' — ' if lang == 'en' else '：') +
                         fill(T(lib()['p402']['refs_shared'], lang), things=shared_text(sc, ks)) + ('.' if lang == 'en' else '。'))
            continue
        if th.get('sheet'):
            sheets_done.add(th['sheet'])
            cnt_ = '' if mass_thing(th) else sheet_count.get(th['sheet'], th.get('count', 1))
            if lang == 'zh' and cnt_ != '':
                cnt_ = ZG.count_phrase(sc.T(th.get('name') or key), cnt_, th.get('mw'))    # 一副纸牌, 一本账本
            lines.append(fill(T(R['prop' if cnt_ != '' else 'prop_nocount'], lang), tag=th['sheet'], name=sc.T(th.get('name') or key), count=cnt_))
            attach.append((th['sheet'], 'prop', 'the prop sheet of %s' % en_text(th.get('name'), key)))
        elif th.get('design'):
            # the thing's true size goes with its design
            scale = (pv.get('scale') if isinstance(pv, dict) else None) or th.get('scale')
            sz = fill(T(lib()['v353']['scale']['ref'], lang), scale=sc.T(scale).rstrip('.。')) if scale else ''
            lines.append(fill(T(R['design'], lang), name=sc.T(th.get('name') or key),
                              design=sc.T(th['design']).rstrip('.。') + sz + ('。' if lang == 'zh' else '.'), tag=sc.label(key)))
    card = sc.place.get('card')
    if card:
        pl_line = fill(T(R['place'], lang), tag=card, name=sc.T(sc.place.get('name')) or card)
        cshared = [k for k in sc.props if (sc.things.get(k) or {}).get('sheet') == card]
        if cshared:
            # a prop drawn on the place card itself attaches once, with the card
            pl_line = pl_line.rstrip('.。') + ('; ' if lang == 'en' else '；') + \
                fill(T(lib()['p402']['refs_shared'], lang), things=shared_text(sc, cshared)) + ('。' if lang == 'zh' else '.')
        lines.append(pl_line)
        attach.append((card, 'place', 'the place card of %s' % en_text(sc.place.get('name'), card)))
        for key, txt in (sc.place.get('card_props') or {}).items():
            th = sc.things.get(key) or {}
            if th.get('sheet'):
                lines.append(fill(T(R['card_prop'], lang), thing=sc.T(txt), card=card, tag=th['sheet']))
    for r in sc.spec.get('refs') or []:
        if isinstance(r, dict) and r.get('tag') and r.get('role') in ('look', 'motion'):
            lines.append(fill(T(R[r['role']], lang), tag=r['tag']))
            attach.append((r['tag'], r['role'], sc.T(r.get('what')) or r['role']))
    if card and not sc.nobody:
        lines.append(fill(T(R['lightline'], lang), card=card))
    return '\n'.join(lines), attach


def group_member(sc, tag, lang=None):
    """the member of a group who speaks its lines, in the build language: the bible's `speaker`,
    else the name before the colon of its `voice` ("the tall guard: flat and dry ..."); '' when the group gives none."""
    lang = lang or sc.lang
    P = sc.P(tag)
    if P.get('kind') != 'group' and people_count(sc, tag)[0] <= 1:
        return ''
    sp = T(P.get('speaker'), lang) if P.get('speaker') else ''
    if sp:
        return sp.strip().rstrip('.。')
    v = T(P.get('voice'), lang) or ''
    m = re.match(r'^\s*([^:：;；,，。]{2,40}?)\s*[:：]', v)
    return m.group(1).strip() if m else ''


def type_how(sc, b, sp, lang):
    """the delivery of a line with no `how`: the beat type's default (lib40 delivery). 2.3.2: no default damps the voice
    (it was "quietly and level", 低声而平稳地, "dry and flat", 干巴巴、语调平平地 …): those types say the line plainly toward
    the partner ("says it to @x", 对着 @x 说); with no partner in the beat, plainly ("says", 说)."""
    D = lib()['delivery']
    txt = T(D.get(getattr(b, 'type', None), D['default']), lang)
    if '{to}' in txt:
        who, w = b.get('who'), b.get('with')
        other = w if sp == who else (who if sp == w else (w or who))
        txt = fill(txt, to=speaker_label(sc, other)) if (other and other != sp and other in sc.people) else ''
    return txt


def speaker_label(sc, sp):
    """how a line's speaker is written in ACTION and LINES alike: a group's speaking
    member with the group's tag ("the tall guard of @fire_group"), else the person's label."""
    if not sp:
        return '?'
    mb = group_member(sc, sp) if sp in sc.people else ''
    if mb:
        return fill(T(lib()['p402']['group_speaker'], sc.lang), member=mb, tag=sc.label(sp))
    return sc.label(sp)


def shared_sheets(sc, people):
    """{a person's own attached sheet: [prop keys whose thing names that same sheet]} (the
    tape measure drawn on Samuel's sheet). Only the person's base sheet, when it is the one attached (no state or
    costume sheet in this scene)."""
    state = sc.spec.get('state') or {}
    costume = sc.spec.get('costume') or {}
    out = {}
    for p in people:
        P = sc.P(p)
        if (state.get(p) and state[p] in (P.get('states') or {})) or (costume.get(p) and costume[p] in (P.get('costumes') or {})):
            continue
        if (P.get('kind') == 'group' and not P.get('sheet')) or (not p.startswith('@') and not P.get('sheet')):
            continue
        tag = P.get('sheet') or p
        ks = [k for k in sorted(sc.props) if (sc.things.get(k) or {}).get('sheet') == tag]
        if ks:
            out[tag] = ks
    return out


def shared_text(sc, keys):
    """The words for the props drawn on another reference's sheet: each thing's design, else its name and where it is."""
    out = []
    for k in keys:
        th = sc.things.get(k) or {}
        pv = sc.props.get(k) if isinstance(sc.props.get(k), dict) else {}
        d = sc.T(th.get('design')).strip().rstrip('.。')
        if not d:
            d = (sc.T(th.get('name') or k) + (' ' if sc.lang == 'en' else '') + sc.T(pv.get('on') or th.get('on'))).strip()
        out.append(d)
    return (', ' if sc.lang == 'en' else '、').join(out)


def goal_block(sc, beats):
    L = lib()
    lang = sc.lang
    g = sc.spec.get('goal')
    if g:
        g = fix_text(sc, retime_text(sc, sc.T(g), None, 'goal'), 'goal', {})
    else:
        who = (', ' if lang == 'en' else '、').join(sc.label(x) for x in sc.cast) or \
            (T(lib()['v40_auto']['nobody']['who'], lang) if sc.nobody else '-')
        end = sc.T(sc.spec.get('end'), 'end') or ''
        if sc.nobody and not end and beats:
            end = sc.T(beats[-1].get('do')) or beats[-1].thing or ''     # the last image of an empty place
        if sc.mode == 'face':
            end = face_prop_text(sc, end, 'end', 'end', None)
        gname = T(L['words']['genre_names'].get(sc.genre, {'en': sc.genre, 'zh': sc.genre}), lang)
        tpl_ = L['format']['goal_auto_nobody' if (sc.nobody and not sc.cast) else 'goal_auto']     # no 人物 label in an empty place
        g = fill(T(tpl_, lang), dur=sc.dur, genre=gname,
                 place=sc.T(sc.place.get('name')) or sc.T(sc.place.get('card')) or '-', who=who, summary='',
                 end=end.rstrip('.。') or (sc.label(beats[-1].who)))
    # no running "events by second" chain (it cost cuts -13 pp); the lines are in LINES
    ev = '' if getattr(sc, 'av', None) else goal_events(sc, beats)
    g = (clean_sentence(g) if lang == 'en' else g) + ev + vo_goal(sc, beats)
    if sc.mode == 'face':
        g += face_treatment(sc)
    return fill(T(L['format']['goal'], lang), goal=g)


def face_treatment(sc):
    """2.0.2: face mode keeps the TREATMENT (the five-part writer prints it as its story paragraph): the intent, the
    stakes, the subtext, the peak and the key image, in the writer's own sentences, after GOAL's summary."""
    tr = sc.spec.get('treatment') if isinstance(sc.spec.get('treatment'), dict) else {}
    if not tr:
        return ''
    lang = sc.lang
    out = []
    for k in ('intent', 'stakes'):
        v = WR._tx(tr.get(k), sc)
        if v:
            out.append(WR._sent(v, lang))
    for k, key in (('subtext', 'story.subtext'), ('peak', 'story.peak'), ('key_image', 'story.key')):
        v = WR._tx(tr.get(k), sc)
        if v:
            out.append(WR.W(key, lang, **{k if k != 'key_image' else 'key': WR._end(v)}))
    if not out:
        return ''
    return ('' if lang == 'zh' else ' ') + WR._join(out, lang)


def goal_events(sc, beats):
    """3.5.1, EN only (a hypothesis, untested): the events by second in GOAL, so a long English prompt keeps its late
    events. The words of the lines stay in their shots."""
    E = lib()['v351']['goal_events']
    if not E.get(sc.lang):
        return ''
    lang = sc.lang
    items = []
    for b in beats:
        do = (b.get('do_events') or b.get('do_final') or sc.T(b.get('do')) or '').strip().rstrip('.。')
        bits = []
        if do:
            bits.append(do)
        for (sp, line, how), vo in zip(b.lines, (b.get('line_vo') or []) + [False] * len(b.lines)):
            if not vo:      # a voice-over is not spoken on screen (it is written word for word in GOAL)
                bits.append(fill(T(E['speaks'], lang), who=sc.label(sp)))
        if not bits:
            continue
        a, e = (0, sc.dur) if sc.mode == 'face' else (b.ts, b.te)
        if sc.mode == 'face':
            t = b.event_t if b.event_t is not None else b.ts
            items.append(fill(T(E['item_at'], lang), t=fmt_t(t), what='; '.join(bits)))
        else:
            items.append(fill(T(E['item'], lang), a=a, b=e, what='; '.join(bits)))
    if not items:
        return ''
    return ' ' + fill(T(E['line'], lang), list=T(E['sep'], lang).join(items))


def format_block(sc, beats):
    L = lib()
    lang = sc.lang
    F = L['format']
    asp = T(F['aspect'].get(sc.aspect, {'en': 'a %s frame' % sc.aspect, 'zh': '%s 画幅' % sc.aspect}), lang)
    nl = [b.i + 1 for b in beats if onscreen_speakers(b)]
    k = sum(len(onscreen_speakers(b, unique=False)) for b in beats)
    if k:
        lines = fill(T(F['lines_one' if k == 1 and 'lines_one' in F else 'lines'], lang), k=k,
                     shots=(', ' if lang == 'en' else '、').join(str(x) for x in nl))
    else:
        lines = T(F['wordless'], lang)
    nvo = [b.i + 1 for b in beats if any(b.line_vo or [])]
    if nvo:
        lines += fill(T(lib()['v40_auto']['vo']['format'], lang), k=sum(sum(1 for v in (b.line_vo or []) if v) for b in beats),
                      shots=(', ' if lang == 'en' else '、').join(map(str, nvo)))
    cuts = [b.te for b in beats[:-1]] if sc.mode != 'face' else []
    if cuts:
        cw = (', ' if lang == 'en' else '、').join(('%s s' % fmt_t(c)) if lang == 'en' else ('%s秒' % fmt_t(c)) for c in cuts)
        head = fill(T(F['head'], lang), aspect=asp, n=len(beats), cuts=cw, lines=lines)
    else:
        head = fill(T(F['one_shot'], lang), aspect=asp, lines=lines)
    law = T(L['laws'][sc.regime], lang)
    doses = []
    if sc.regime == 'handheld':
        for d in sc.doses:
            doses.append(T(stunt_pick(sc, 'dose', L['doses'][d]) if d == 'fight' else L['doses'][d], lang))
    glass = T(L['glass'].get(sc.glass, {}), lang)
    out = [head, law] + doses + ([glass] if glass else [])
    txt = (' ' if lang == 'en' else '').join(out)
    jr = join_route(sc) if sc.carry else None
    if sc.carry and sc.carry.get('last_frame') and jr and jr.get('start_frame'):
        # only when the surface passes the previous clip's last frame as this clip's start frame
        txt += '\n' + fill(T(F['first'], lang), prev=sc.spec.get('continues'), last=sc.carry['last_frame'].rstrip('.。'))
    return txt


def cast_block(sc, beats):
    """CAST keeps only what WHO PLAYS WHAT does not: a habit asked for by `tics`, and the inert
    people; the house line and each person's want, hides and voice live in WHO PLAYS WHAT. '' when nothing is left."""
    L = lib()
    lang = sc.lang
    if getattr(sc, 'av', None):
        lines = [T(L['format']['cast'], lang)]
        tics = sc.spec.get('tics')
        for p in [x for x in first_appearance(sc, beats) if x in sc.cast or x in sc.extras]:
            P = sc.P(p)
            if p in sc.inert:
                st = sc.T(P.get('_state_text')) or P.get('_state') or T(lib()['v353']['inert']['state_default'], lang)
                lines.append(fill(T(lib()['v353']['inert']['cast'], lang), who=sc.label(p), state=st.rstrip('.。')))
                continue
            if P.get('behaviour') and (tics is True or (isinstance(tics, list) and p in tics)):
                lines.append(sc.label(p) + ' — ' + T(lib()['v353']['cast']['tics'], lang) +
                             fix_text(sc, sc.T(P['behaviour']).rstrip('.。'), 'bible %s behaviour' % p, {},
                                      codes=('F-CENTRE', 'F-THING', 'F-SIMILE', 'F-EYES', 'F-GLOW')) + ('.' if lang == 'en' else '。'))
        return '\n'.join(lines) if len(lines) > 1 else ''
    lines = [T(L['format']['cast'], lang), AC.house_line(lang)]
    want = sc.spec.get('want') or {}
    tics = sc.spec.get('tics')
    for p in [x for x in first_appearance(sc, beats) if x in sc.cast or x in sc.extras]:
        P = sc.P(p)
        bits = []
        if p in sc.inert:
            # a dead or unconscious person: no behaviour, no breath
            st = sc.T(P.get('_state_text')) or P.get('_state') or T(lib()['v353']['inert']['state_default'], lang)
            lines.append(fill(T(lib()['v353']['inert']['cast'], lang), who=sc.label(p), state=st.rstrip('.。')))
            continue
        # the bible's behaviour only when
        # the spec asks for it (`tics`: true, or a list of tags)
        if P.get('behaviour') and (tics is True or (isinstance(tics, list) and p in tics)):
            bits.append(T(lib()['v353']['cast']['tics'], lang) + fix_text(sc, sc.T(P['behaviour']).rstrip('.。'), 'bible %s behaviour' % p, {},
                                                                         codes=('F-CENTRE', 'F-THING', 'F-SIMILE', 'F-EYES', 'F-GLOW')))
        if P.get('voice'):
            bits.append(('Voice: ' if lang == 'en' else '声音：') + sc.T(P['voice']).rstrip('.。'))
        if want.get(p):
            w = fix_text(sc, sc.T(want[p]), 'want %s' % p, {}, codes=('F-CENTRE', 'F-THING', 'F-SIMILE', 'F-GLOW'))
            bits.append(('In this scene: ' if lang == 'en' else '这一段里：') + w.rstrip('.。'))
        if bits:
            j = '. ' if lang == 'en' else '。'
            lines.append(sc.label(p) + ' — ' + j.join(bits) + ('.' if lang == 'en' else '。'))
    return '\n'.join(lines)


def place_block(sc, beats):
    L = lib()
    lang = sc.lang
    F = L['format']
    pl = sc.place
    card = pl.get('card') or sc.T(pl.get('name')) or '-'
    mp = fix_text(sc, sc.T(pl.get('map')), 'bible place map', {}, codes=('F-CENTRE', 'F-THING', 'F-SIMILE'))
    out = [fill(T(F['place'], lang), card=card, map=(mp or sc.T(pl.get('name')) or '-').rstrip('.。') + ('。' if lang == 'zh' else '.'))]
    if pl.get('landmarks'):
        out.append(fill(T(F['landmarks'], lang), list=('、' if lang == 'zh' else ', ').join(sc.T(x) for x in pl['landmarks'])))
    items = []
    used = []
    for b in beats:
        if b.setup not in used:
            used.append(b.setup)
    for k in [x for x in sc.setup_keys if x in used]:
        s = sc.setups[k]
        bh = sc.T(s.get('behind'))
        # no hand-written sees text and no free "Sides" line: who is where comes from the plan (WHERE EVERYONE
        # IS, and WHERE in every shot); a hand-written sees names absent people
        items.append(fill(T(F['setup_item'], lang), k=k, text=setup_text(sc, k),
                          card=T(F['setup_card'], lang) if s.get('card') else '',
                          behind=fill(T(F['setup_behind'], lang), behind=bh) if bh else ''))
    if not (sc.blk and sc.mode == 'scene'):
        # with a plan the set-ups are defined once, in WHERE EVERYONE IS (one home per fact)
        out.append(fill(T(F['setups'], lang), list=('；' if lang == 'zh' else '; ').join(items)))
    if sc.newlight:
        out.append(twin_rewrite(sc, place_light_block(sc), 0.0, float(sc.dur)))
    elif pl.get('light'):
        out.append(fill(T(F['place_light'], lang), light=sc.T(pl['light']).rstrip('.。') + ('。' if lang == 'zh' else '.')))
    return '\n'.join(out)


def sees_text(sc, k):
    """The set-up's sees field in words: which side it looks at, whose face it sees, who is seen from behind."""
    m = setup_sees(sc, k)
    if not m:
        return ''
    lang = sc.lang
    S = lib()['v351']['sees']
    j = '、' if lang == 'zh' else ', '
    v = sc.setups[k].get('sees') if isinstance(sc.setups[k].get('sees'), dict) else {}
    out = ''
    if v.get('side'):
        out += fill(T(S['side'], lang), side=sc.T(v['side']))
    faces = [sc.label(t) for t, x in m.items() if x == 'face']
    sides = [sc.label(t) for t, x in m.items() if x == 'side']
    backs = [sc.label(t) for t, x in m.items() if x == 'back']
    if faces:
        out += fill(T(S['faces'], lang), list=j.join(faces))
    if sides:
        out += fill(T(S['profiles'], lang), list=j.join(sides))
    if backs:
        out += fill(T(S['backs'], lang), list=j.join(backs))
    return out


def place_light_block(sc):
    """The place's light once, from the card (LIGHT35 3.7): key, hardness, colour, kelvin by the colour words,
    the landing, the second source, the glows, the air, the texture of the dark."""
    L = lib()
    lang = sc.lang
    G = L['light_gen']
    LT = card_light(sc)
    key = LT['key']
    st = G['sources'][key['type']]
    srcn = _tx(key.get('what'), lang) or _tx(st['name'], lang)
    colour = _tx(key.get('colour'), lang) or _tx(st['colour'], lang)
    kp = _tx(key.get('place'), lang)
    if not kp:
        # a key behind the card's viewpoint is called behind it (az 180 was "to the left")
        KP = lib()['v402l']['key_place']
        rel = wrap180(float(key.get('az', 0)))
        sw = _tx(G['geometry']['side_words']['neg' if rel < 0 else 'pos'], lang)
        if abs(rel) <= KP['ahead_max']:
            kp = _tx(KP['ahead'], lang)
        elif abs(rel) <= KP['side_max']:
            kp = _fmt(_tx(KP['side'], lang), side=sw)
        elif abs(rel) < KP['behind_min']:
            kp = _fmt(_tx(KP['behind_side'], lang), side=sw)
        else:
            kp = _tx(KP['behind'], lang)
    # the second source only from the bible; without one the shadow sides take the key's own bounce
    second, sec_k = light_second(LT, lang)
    V2 = lib()['v402l']['second']
    if not second:
        tip = fill(V2['tip'], bounce=light_bounce(LT, 'en'))
        if tip not in sc.tips:
            sc.tips.append(tip)
        second = light_bounce(LT, lang)
    else:
        hk = V2['hour_kind'].get(sec_k)
        ph_en = canon((LT.get('second') or {}).get('phrase'))
        day_words = _rx402(V2['day_rx_en'], re.I).search(ph_en)
        if card_hour(sc) in V2['night_hours'] and (day_words or (hk and not _rx402(V2['night_rx_en'], re.I).search(ph_en))):
            ck = ('light.second', 'F-LIGHT-HOUR', fill(V2['hour_check'], phrase=canon((LT.get('second') or {}).get('phrase')),
                                                       type=sec_k or '-', kind=hk or 'day', hour=card_hour(sc)))
            if ck not in sc.checks:
                sc.checks.append(ck)
    glows = [_tx(g.get('what'), lang) for g in (LT.get('glows') or []) if isinstance(g, dict)] or [srcn]
    ak = (LT.get('air') or {}).get('kind')
    if ak == 'breath' and not is_cold(sc):
        ak = None
    air_s = ''
    if ak and ak in G['air']['kinds']:
        a = _fmt(_tx(G['air']['kinds'][ak], lang), beam=_tx(st['beam'], lang), src=srcn, colour=colour)
        air_s = (a[0].upper() + a[1:] + '. ') if lang == 'en' else (a + '。')
    dark = _tx(LT.get('dark'), lang) or sc.T(sc.place.get('ground')) or ('the far corners' if lang == 'en' else '远处的角落')
    hard = G['place_block']['hardness']['true' if st.get('hard') else 'false']
    kel = ''      # no engine kelvin (it was an EN-only number); the colour words are the card's
    tinted = tint_fn(st, key, lang)
    return _fmt(_tx(G['place_block'], lang), key_what=srcn, key_place=kp, hardness=_tx(hard, lang), colour=colour, kelvin=kel,
                lands=_tx(key.get('lands'), lang) or _fmt(tinted(_tx(st['lands'], lang)), src=srcn, who='', side='', other='', open='', colour=colour),
                second=second,
                glows=(', ' if lang == 'en' else '、').join(glows), air_sentence=air_s, dark=dark)


def body_once(sc, b):
    """2.4.0: True when this hit shot's body line drops the general chain (the head gives first, then the shoulders, the
    hips, the feet stumbling and planting): the closing line's fight physics says it for every hit, else the first hit
    shot that prints it keeps it. `frame_words: "full"`: never (the 2.3.2 line in every hit shot)."""
    if WR.frame_full(sc):
        return False
    lang = sc.lang
    try:
        law = T(stunt_pick(sc, 'physics', lib()['physics']['fight']), lang)
        if law and law in physics_block(sc, sc.beats):
            return True
        first = [x.i for x in sc.beats if 'hit' in x.needs and x['with'] and beat_power(sc, x) not in ('tap', 'light')
                 and not beat_pad(sc, x) and not wrestle_mode(sc)]
        return bool(first) and b.i != min(first)
    except Exception:
        return False


def physics_block(sc, beats):
    L = lib()
    lang = sc.lang
    P = L['physics']
    PH = lib()['v40_auto']['physics']
    floaters = [x for x in dict.fromkeys(sc.cast + sc.extras) if sc.floats(x)]
    if sc.nobody:
        out = [T(PH['base_nobody'], lang)]      # no feet, no hair in a place with no people
    elif floaters:
        # a floating being stands nowhere: the base names only the feet that stand, and the float has its own line
        out = [T(PH['base_float'], lang)]
        ground = sc.T(sc.place.get('ground')) or T(L['words']['floor'], lang)
        out += [fill(T(PH['float_line'], lang), who=sc.label(x), ground=ground) for x in floaters]
    else:
        out = [T(P['base'], lang)]
    needs = set().union(*[b.needs for b in beats]) if beats else set()
    if 'walk' in needs:
        out.append(T(P['walk'], lang))
    V5 = L['v351']
    runners = [x for x in dict.fromkeys(b.who for b in beats if 'run' in b.needs) if not sc.is_animal(x)]
    if 'run' in needs and runners:   # an animal's run is in its own physics line
        one = [x for x in runners if sc.one_armed(x)]
        if len(one) == len(runners):
            out.append(sing_limbs(sc, one[0], T(P['run'], lang), lang))   # every runner one-armed: the run line is singular
        else:
            out.append(T(P['run'], lang))
        for x in one:
            out.append(fill(T(V5['one_arm']['run'], lang), who=sc.label(x)))
    if 'grab' in needs:
        out.append(T(V5.get('grab_physics') or lib()['v353']['grab']['physics'], lang))
        if any('grab' in b.needs and (RX['struggle_en'].search(grab_texts(b, b.do_c or '', b.do_z or '')) or
                                      RX['struggle_zh'].search(grab_texts(b, b.do_c or '', b.do_z or ''))) for b in beats):
            out.append(T(lib()['v353']['grab']['physics_struggle'], lang))
    hits = [b for b in beats if 'hit' in b.needs and b['with']]
    if 'hit' in needs:
        # 4.0 B31/B45: the fight law only for two blows or more or an exchange; one blow gets one physics line; the
        # attacker's own pad is a blow, not a drill
        def attacker_of(b):
            recv = contact_on(b)
            return b['with'] if recv == b.who else b.who
        drill = [b for b in hits if beat_pad(sc, b) and not pad_weapon(sc, b, attacker_of(b))]
        blows = [b for b in hits if b not in drill and beat_power(sc, b) != 'tap']
        fights = [b for b in blows if not (blow_count(sc, b)[0] == 1 and not blow_count(sc, b)[1]) and not pad_weapon(sc, b, attacker_of(b))]
        if fights or not hits:
            out.append(T(stunt_pick(sc, 'physics', P['fight']), lang))
            out.append(T(stunt_pick(sc, 'law', L['fight']['law']), lang))
        elif blows:
            out.append(T(lib()['v40_auto']['blow']['physics_single'], lang))
        else:
            out.append(T(V5['pad']['physics'], lang))
    animals = [x for x in dict.fromkeys(sc.cast + sc.extras) if sc.is_animal(x)]
    for c in ('hoofed', 'pawed'):
        mine = [x for x in animals if sc.animal_class(x) == c]
        if mine:
            mane = any(ZG.has_mane(animal_species_zh(sc, x)) for x in mine)      # a cow has no mane
            out.append(fill(T(V5['animal']['physics'][c], lang), list=('、' if lang == 'zh' else ', ').join(sc.label(x) for x in mine),
                            ground=sc.T(sc.place.get('ground')) or T(L['words']['floor'], lang),
                            mane=V5['animal']['mane_zh']['mane' if mane else 'none'],
                            mane_en=V5['animal']['mane_en']['mane' if mane else 'none']))
    for key in sc.props:
        th = sc.things.get(key) or {}
        if th.get('physics'):
            wt = sc.T(th.get('weight')) or ''     # no "{tag}, : {physics}" when the weight is empty
            out.append(fill(T(P['thing'] if wt else P['thing_plain'], lang), tag=sc.label(key), weight=wt,
                            physics=sc.T(th['physics']).rstrip('.。')) + ('。' if lang == 'zh' else '.'))
    if is_cold(sc) and not sc.nobody and any(not sc.is_animal(x) and x not in sc.inert for x in sc.cast + sc.extras):
        out.append(T(P['cold'], lang))
    return (' ' if lang == 'en' else '').join(out)


def is_cold(sc):
    """the place, the hour or the weather is cold: `cold` on the spec or the place (a bool wins), snow
    weather or a snow air on the card, or snow, frost or winter words in the place, its card state or hour."""
    if getattr(sc, '_cold', None) is None:
        sc._cold = _cold(sc)
    return sc._cold


def _cold(sc):
    for src in (sc.spec, sc.place):
        if isinstance(src.get('cold'), bool):
            return src['cold']
    if sc.weather and sc.weather.get('kind') == 'snow':
        return True
    LT = sc.place.get('light') if isinstance(sc.place.get('light'), dict) else {}
    if (LT.get('air') or {}).get('kind') == 'snow':
        return True
    C = lib()['physics']['cold']
    pl = sc.place
    blob = ' '.join([canon(pl.get(k)) + ' ' + T(pl.get(k), 'zh') for k in ('name', 'map', 'sky', 'ground')] +
                    [str(sc.spec.get(k) or '') for k in ('place_state', 'hour')])
    # an idiom or a thing is not the weather (饱经风霜 is weathered, frosted glass is glass), and a place
    # written in the heat stays warm
    blob = _rx402(C['neg_zh']).sub(' ', _rx402(C['neg_en'], re.I).sub(' ', blob))
    if _rx402(C['heat_en'], re.I).search(blob) or _rx402(C['heat_zh']).search(blob):
        return False
    return bool(re.search(C['rx_en'], blob, re.I) or re.search(C['rx_zh'], blob))


def weather_block(sc):
    if not sc.weather:
        return ''
    L = lib()
    lang = sc.lang
    W = L['weather']
    kind = weather_kind(sc)
    if weather_indoor(sc):
        return fill(T(W['indoor'], lang), noun=T(kind['noun'], lang))
    dens = sc.weather.get('density') if sc.weather.get('density') in W['density_words'] else 'medium'
    return fill(T(W['global'], lang), density=T(W['density_words'][dens], lang), noun=T(kind['noun'], lang),
                verb=weather_verb_zh(sc) if lang == 'zh' else '')


def played_music(sc, beats, lang):
    """the music the people of the scene play, when the part's sound bed names in-scene instruments or
    players (the place's live sound, the beats' sfx, the spec's own sound and end: a feast with hand drums, a street
    band): (True, the instruments in lang); else (False, ''). The default policy (no music at any moment) stays."""
    A = lib()['audio']['played']
    srcs = [sc.place.get('sound'), sc.spec.get('sound'), sc.spec.get('ambience'), sc.spec.get('end')] + \
        [b.get('sfx') for b in beats]
    rx_en = RX.get('_played_en') or RX.setdefault('_played_en', re.compile(A['rx_en'], re.I))
    rx_zh = RX.get('_played_zh') or RX.setdefault('_played_zh', re.compile(A['rx_zh']))
    hit, words = False, []
    for v in srcs:
        if not v:
            continue
        en, zh = canon(v), T(v, 'zh')
        en = en if en and not RX['han'].search(en) else ''
        zh = zh if zh and RX['han'].search(zh) else ''
        rx_dev = RX.get('_played_dev') or RX.setdefault('_played_dev', re.compile(A['rx_device'], re.I))
        if rx_dev.search(en) or rx_dev.search(zh):
            continue        # music from a radio or a gramophone is no one's playing (the default policy stands)
        me = list(rx_en.finditer(en)) if en else []
        mz = list(rx_zh.finditer(zh)) if zh else []
        if me or mz:
            hit = True
        for m in (mz if lang == 'zh' else me):
            w = m.group(0).lower() if lang == 'en' else m.group(0)
            if w not in words:
                words.append(w)
    if not hit:
        return False, ''
    return True, ('、' if lang == 'zh' else ', ').join(words[:4])


def recorded_music(sc, beats, lang):
    """a song, a record or a radio playing in the scene's own world, named by the spec (the place's sound, the beats'
    sfx and do, the spec's sound and end: "a slow song plays from the small speaker on the bar"): (True, what plays, in
    lang); else (False, ''). A music word counts only with a playing verb or a source in the same clause."""
    A = lib()['audio']['played']
    rx = {k: RX.get('_rec_' + k) or RX.setdefault('_rec_' + k, re.compile(A[k], re.I))
          for k in ('rx_rec_en', 'rx_rec_play_en', 'rx_rec_zh', 'rx_rec_play_zh')}
    srcs = [sc.place.get('sound'), sc.spec.get('sound'), sc.spec.get('ambience'), sc.spec.get('end')] + \
        [b.get('sfx') for b in beats] + [b.get('do') for b in beats]
    hit, words, seen = False, [], set()
    for v in srcs:
        if not v:
            continue
        en, zh = canon(v), T(v, 'zh')
        en = en if en and not RX['han'].search(en) else ''
        zh = zh if zh and RX['han'].search(zh) else ''
        for txt, k in ((en, 'en'), (zh, 'zh')):
            for clause in re.split(r'[;；。.!?！？]', txt or ''):
                if 'no music' in clause.lower() or '没有音乐' in clause:
                    continue
                ms = list(rx['rx_rec_' + k].finditer(clause))
                if ms and rx['rx_rec_play_' + k].search(clause):
                    hit = True
                    if k == lang:
                        for m in ms:
                            w = m.group(0).strip().lower() if k == 'en' else m.group(0)
                            key = re.sub(r'^(?:a|an|the|one|some)\s+', '', w)
                            if key not in seen:
                                seen.add(key)
                                words.append(w)
    if not hit:
        return False, ''
    return True, ('、' if lang == 'zh' else ', ').join(words[:3])


def music_policy(sc, beats, text, lang):
    """The no-music sentence of an audio policy text, or the played-music one when the scene plays its own."""
    A = lib()['audio']['played']
    if not any(onscreen_speakers(b, unique=False) or any(b.line_vo or []) for b in beats):
        # a wordless scene gets no lines policy (no "spoken lines", no dialogue mix)
        for a_, b_ in lib()['audio']['wordless']['swaps'].get(lang, []):
            text = text.replace(a_, b_)
    on, lst = played_music(sc, beats, lang)
    if on:
        line = fill(A[lang] if lang in A else A['en'], list=fill(A['list_' + lang], list=lst) if lst else '')
        return text.replace(A['no_music'][lang], line)
    # a song, a record or a radio playing in the scene's own world (a dance to a song from the bar's speaker)
    on, lst = recorded_music(sc, beats, lang)
    if on:
        line = fill(T(A['recorded'], lang), list=fill(A['list_' + lang], list=lst) if lst else '')
        return text.replace(A['no_music'][lang], line)
    return text


def sound_block(sc, beats):
    L = lib()
    lang = sc.lang
    A = L['audio']
    amb = sc.T(sc.spec.get('sound')) or sc.T(sc.place.get('sound')) or T(A['ambience_default'], lang)
    if sc.weather:
        ws = L['weather']['kinds'].get(sc.weather.get('kind'), {}).get('sound')
        if ws and not name_words(T(ws, lang)) <= name_words(amb):     # the place already names it
            amb += ('; ' if lang == 'en' else '；') + T(ws, lang)
    sfx = [sc.T(b.get('sfx')) for b in beats if b.get('sfx')]
    sfx_t = (': ' + '; '.join(sfx)) if (sfx and lang == 'en') else (('：' + '；'.join(sfx)) if sfx else '')
    vs = []
    for p in ([] if R6.speech() else first_appearance(sc, beats)):     # the voice is printed once, in WHO PLAYS WHAT
        if sc.P(p).get('voice') and any(l[0] == p for b in beats for l in b.lines):
            vs.append(sc.label(p) + (' — ' if lang == 'en' else '——') + sc.T(sc.P(p)['voice']).rstrip('.。'))   # no 声音：@x：
    voices = fill(T(A['voices'], lang), list=('; ' if lang == 'en' else '；').join(vs)) if vs else ''
    for b in beats:
        for (sp, line, how), (a, e), vo in zip(b.lines, b.windows, b.line_vo or [False] * len(b.lines)):
            if vo:
                voices += vo_text(sc, 'sound', sp, line, how, a, e, '')    # the voice-over in SOUND too
    return music_policy(sc, beats, fill(T(A['end'], lang), place=sc.T(sc.place.get('name')) or sc.T(sc.place.get('card')) or '-',
                                        ambience=amb, sfx=sfx_t, voices=voices), lang)


_NAME_STOP = {'the', 'and', 'with', 'its', 'his', 'her', 'their', 'over', 'from', 'into', 'onto', 'that', 'this'}


def name_words(s):
    """The content of a name for comparing two names of one thing: its Han characters, or its English words."""
    if RX['han'].search(s or ''):
        return set(RX['han'].findall(s)) - set('的了着一个盏只那这')
    return {w for w in re.findall(r'[a-z]+', (s or '').lower()) if len(w) > 2 and w not in _NAME_STOP}


def same_thing(a, b):
    """Two names of one thing."""
    ka, kb = name_words(a), name_words(b)
    return bool(ka and kb) and (ka <= kb or kb <= ka)


def place_look(sc):
    """The place's own lights for the STYLE line: {glows} (the key and its first glow), {key}, and the palette and
    accent derived from the card's light when the bible gives none."""
    L = lib()
    lang = sc.lang
    W = L['v351']['look']
    pl = sc.place
    names, key, colour, shade = [], '', '', ''
    if sc.newlight:
        LT = card_light(sc)
        st = L['light_gen']['sources'][LT['key']['type']]
        key = _tx(LT['key'].get('what'), lang) or _tx(st['name'], lang)
        colour = _tx(LT['key'].get('colour'), lang) or _tx(st['colour'], lang)
        # the shadow colour of the bible's own second source, read from its words; none without one
        shade = light_shade(LT, LT['key']['type'], lang) if light_second(LT, lang)[0] else ''
        names = [key] + [_tx(g.get('what'), lang) for g in (LT.get('glows') or []) if isinstance(g, dict)]
    else:
        key = sc.T(pl.get('key')) or (T(W['sun'], lang) if isinstance(pl.get('sun'), dict) else '')
        names = ([key] if key else []) + [sc.T(g) for g in (pl.get('glows') or [])]
    uniq = []
    for n in (n.strip() for n in names if n and n.strip()):
        if not any(same_thing(n, u) for u in uniq):     # one source, one name
            uniq.append(n)
    names = uniq[:2]
    glows = (', ' if lang == 'en' else '、').join(names) if names else T(W['glows_default'], lang)
    key = key or T(W['key_default'], lang)
    ground = sc.T(pl.get('ground'))
    if colour:
        pal = fill(T(W['palette'], lang), colour=colour, key=key, shade=(fill(T(W['shade'], lang), shade=shade) if shade else ''),
                   ground=ground or T(W['ground_default'], lang))
    else:
        pal = T(W['palette_plain'], lang)
    acc = names[1] if len(names) > 1 else T(W['accent_default'], lang)
    return {'glows': glows, 'key': key, 'palette': pal, 'accent': acc}


def style_block(sc):
    L = lib()
    lang = sc.lang
    pl = sc.place
    hour = pl.get('hour') or 'day'
    g = L['genres'].get(sc.genre, L['genres']['drama'])
    lk = L['looks']['genres'].get(sc.genre) or L['looks']['genres']['drama']
    if lk:
        # the genre LOOK line, word for word (LIGHT35 4); 3.5.1: its lights, palette and accent come from the place
        #
        P = place_look(sc)
        LT = pl.get('light') if isinstance(pl.get('light'), dict) else {}
        pal = sc.T(LT.get('palette')) or sc.T(pl.get('palette')) or P['palette']
        acc = LT.get('accent') if isinstance(LT.get('accent'), dict) else None
        acc_t = (sc.T(acc.get('what')) if acc else '') or sc.T(pl.get('accent')) or P['accent']
        # the darks take the card's own shade colour, and the wet glints only a wet place
        V4L = lib()['v402l']['look']
        darkc = light_shade(card_light(sc), LT['key']['type'], lang) if sc.newlight else _tx(V4L['darkc_default'], lang)
        gk = sc.genre if sc.genre in L['looks']['genres'] else 'drama'
        wet_skin, wet_surf = place_wet(sc)
        wet = _tx(V4L['wet'][gk], lang) if gk in V4L['wet'] and (wet_surf if gk == 'noir' else wet_skin) else ''
        if lang == 'zh' and acc_t and pal.rstrip('。.').endswith(acc_t) and len(pal.rstrip('。.')) > len(acc_t):
            # "一件黄雨衣，黄雨衣是唯一的点缀色": the accent is said once
            pal = re.sub(r'[、，,和与及]\s*$', '', pal.rstrip('。.')[:-len(acc_t)].rstrip())
        txt = _fmt(_tx(lk, lang), palette=pal, accent=acc_t, glows=P['glows'], key=P['key'], darkc=darkc, wet=wet)
        # the stock of the
        # card's own hour
        old_s, by_h = lib()['v353']['sky']['look'][lang]
        if old_s in txt:
            txt = txt.replace(old_s, by_h.get(card_hour(sc), by_h['day']))
        style = sc.T(sc.bible.get('style')) if isinstance(sc.bible.get('style'), (dict, str)) else ''
        return txt + ((' ' if lang == 'en' else '') + style if style else '')
    stock_key = g.get('stock') or ('neon' if hour == 'neon' else ('night' if hour == 'night' else ('dusk' if hour == 'dusk' else 'day')))
    stock = T(L['stocks'][stock_key], lang)
    style = sc.T((sc.bible.get('style') or {})) if isinstance(sc.bible.get('style'), (dict, str)) else ''
    look = T(g, lang)
    txt = fill(T(L['light']['style'], lang), stock=stock,
               palette=sc.T(pl.get('palette')) or T(L['light']['palette_default'], lang),
               accent=sc.T(pl.get('accent')) or T(L['light']['accent_default'], lang), look=look)
    if style:
        txt += (' ' if lang == 'en' else '') + style
    return txt


def heard_only(sc, people):
    """the people the blocking plan never puts in the frame during the part (off the whole time: an
    off-screen voice, a voice behind a wall or a door). Without a plan, nobody (the old count stands)."""
    blk = getattr(sc, 'blk', None)
    if not blk or not getattr(blk, 'tags', None):
        return []
    far = {f['who'] for f in (sc.far or [])}
    dur = float(sc.spec.get('dur') or getattr(blk, 'dur', 0) or 0)
    if dur <= 0:
        return []
    on = set(blk.present(0.0, dur))
    return [p for p in people if p in blk.tags and p not in on and p not in far and not sc.is_animal(p)]


_OFF_V = r"(?:takes?|took|taking|pulls?|pulled|pulling|slips?|slipped|lifts?|lifted|peels?|peeled|tugs?|tugged|whips?|yanks?|" \
         r"strips?|shrugs?|eases?|draws?|unties?|unpins?|unclips?|unbuckles?)"
# the item taken off is the act's own object: "pulls the cap off her head", "takes off his glasses", "removes the tie";
# never what it is taken off from ("takes his jacket off the chair" takes no worn item off)
OFF_EN = re.compile(r"\b" + _OFF_V + r"\s+off\s+(?P<o2>[^,;.]{1,40})|\b" + _OFF_V + r"\s+(?P<o1>[^,;.]{1,40}?)\s+off\b(?=\s*(?:$|[,;.]|(?:her|his|their|its)\s|and\b|in\b|with\b|at\b|then\b))|"
                    r"\b(?:removes?|removed|removing|doffs?)\s+(?P<o3>[^,;.]{1,40})", re.I)
OFF_ZH = re.compile(r'把(?P<o1>[^，。；]{1,16}?)(?:摘|脱|取|拿|扯|解)(?:下|掉)|(?:摘|脱|取|扯|解)(?:下|掉)了?(?P<o2>[^，。；]{1,12})')
GARMENT_ZH = '帽鞋靴袜衣裤裙巾镜套袍衫褂罩表链环'


def costume_items(text):
    """[(the item's words, its head noun)] of a costume text ("a navy cloth surgical cap with small white dots, ..."
    -> ("the navy cloth surgical cap", "cap"))."""
    out = []
    if RX['han'].search(text):
        for it in re.split(r'[，、；,;]|和|配|搭配|外加|外面?(?:套|穿|罩)着?(?:一[件顶条双副个])?|里面?(?:是|穿着?)|下面?穿着?', text):
            it = re.sub(r'^(?:一|两)[件顶条双副个只块]', '', it.strip())
            if len(it) >= 2:
                head = it[-1] if it[-1] in GARMENT_ZH else it[-2:]
                out.append((it, head))
        return out
    for it in re.split(r'[,;]|\s+(?:over|under|and|beneath)\s+', text):
        if re.search(r'\b(?:hangs?|lies|lie|sits?|is|are|rests?|stands?)\b', it):
            continue        # a clause about a thing elsewhere ("his jacket hangs on a chair") is not worn
        it = re.split(r'\s+(?:with|in|on|at|from|by|tied|worn|pushed|rolled|buttoned|open|tucked)\b', it.strip(), 1)[0].strip()
        ws = re.findall(r"[A-Za-z][\w'-]*", it)
        if not ws:
            continue
        core = re.sub(r'^(?:a|an|the|his|her|their|one|two|some)\s+', '', it, flags=re.I)
        out.append(('the ' + core, ws[-1].lower()))
    return out


def costume_off(sc, p, cos_text):
    """(the item's words, the second) when an act of person p in this clip takes a costume item off ("at 19s she pulls
    the navy cloth cap off her head"): the costume lock then holds that item only until that second; None otherwise."""
    if not cos_text:
        return None
    items = costume_items(cos_text)
    if not items:
        return None
    acts = []
    for b in sc.beats or []:
        if b.get('opener_shot'):
            continue
        mine = b.who == p
        tn = b.get('turn') if isinstance(b.get('turn'), dict) else {}
        ls = b.get('listens') if isinstance(b.get('listens'), dict) else {}
        lk = b.get('leak')
        for v, own, t0 in ((b.get('by'), mine, None), (tn.get('by'), mine, tn.get('t')), (ls.get('by'), ls.get('who') == p, None),
                           (lk if not (isinstance(lk, dict) and lk.get('who')) else lk.get('text') or {k: x for k, x in lk.items() if k in ('en', 'zh')},
                            (lk.get('who') == p) if isinstance(lk, dict) and lk.get('who') else mine, None)):
            if v and own:
                acts.append((sc.T(v), t0))
        for c in re.split(r'[;；]', sc.T(b.get('do')) or ''):
            tags = RX['tag'].findall(c)
            if (tags and tags[0] == p) or (not tags and mine):
                acts.append((c, None))
    for txt, t0 in acts:
        for cl in re.split(r'[;；]|(?<=[.。])\s', txt or ''):
            zh = bool(RX['han'].search(cl))
            objs = [m.group('o1') or m.group('o2') or (m.groupdict().get('o3') or '') for m in (OFF_ZH if zh else OFF_EN).finditer(cl)]
            objs = [o for o in objs if o]
            if not objs:
                continue
            for words, head in items:
                hit = any((head in o) if RX['han'].search(head) else re.search(r'\b' + re.escape(head) + r'(?:s|es)?\b', o, re.I)
                          for o in objs)
                if not hit:
                    continue
                t = t0 if isinstance(t0, (int, float)) and not isinstance(t0, bool) else AC.act_time(cl)
                if t is None:
                    t = AC.act_time(txt)
                if t is not None:
                    return words, float(t)
    return None


def locks_block(sc, beats):
    L = lib()
    lang = sc.lang
    K = L['locks']
    out = [T(L['format']['locks'], lang)]
    people = [p for p in first_appearance(sc, beats) if p in sc.cast or p in sc.extras or p in [f['who'] for f in sc.far]]
    # a person the plan never puts in the frame (an off-screen voice, a voice behind a wall or a door)
    # is no person in the frame: never counted in "exactly N"; the voice line itself says whose voice it is
    heard = set(heard_only(sc, people))
    people = [p for p in people if p not in heard]
    named = [p for p in people if sc.P(p).get('kind') != 'group']
    animals = [p for p in named if sc.is_animal(p)]
    humans = [p for p in named if not sc.is_animal(p)]
    A5 = L['v351']['animal']
    jn = ', ' if lang == 'en' else '、'

    def num(n):
        return L['words']['numbers'][n] if (lang == 'en' and n < len(L['words']['numbers'])) else n
    counts = {p: people_count(sc, p) for p in humans}
    # every group with a `count` is counted by its members and listed with its count, a
    # sheet or not; a group without one (about 20) and the place's own crowd stand apart, in the background, never
    # inside "exactly N"
    fg_groups = [p for p in people if sc.P(p).get('kind') == 'group' and counted_group(sc, p)]
    bg_groups = [p for p in people if sc.P(p).get('kind') == 'group' and p not in fg_groups]
    several = [p for p in humans if counts[p][0] > 1] + fg_groups
    n_people = sum(c[0] for c in counts.values()) + sum(people_count(sc, p)[0] for p in fg_groups)
    C4 = lib()['v40_auto']['count']
    P4 = lib()['p402']
    bg = background_people(sc, beats, bg_groups)
    items = [fill(T(C4['member'], lang), tag=sc.label(p), count=num(people_count(sc, p)[0]), noun=people_count(sc, p)[1])
             if p in several else sc.label(p) for p in humans + fg_groups]
    if animals and bg:
        out.append(fill(T(P4['count_bg_an'], lang), bg=bg, n=num(n_people), m=num(len(animals)),
                        people=jn.join(items) or '-', animals=jn.join(sc.label(p) for p in animals),
                        ps=T(A5['person' if n_people == 1 else 'people'], lang),
                        an=T(A5['animal_one' if len(animals) == 1 else 'animal_many'], lang)))
    elif bg and (humans or fg_groups):
        out.append(fill(T(P4['count_bg'], lang), bg=bg, n=num(n_people), list=jn.join(items),
                        ps=T(A5['person' if n_people == 1 else 'people'], lang)))
    elif animals:
        out.append(fill(T(A5['count'], lang), n=num(n_people), m=num(len(animals)),
                        people=jn.join(items) or '-', animals=jn.join(sc.label(p) for p in animals),
                        ps=T(A5['person' if n_people == 1 else 'people'], lang),
                        an=T(A5['animal_one' if len(animals) == 1 else 'animal_many'], lang)))
    elif sc.nobody and sc.far:
        out.append(fill(T(lib()['v40_auto']['nobody']['lock_far'], lang), list=jn.join(sc.label(f['who']) for f in sc.far)))
    elif sc.nobody:
        out.append(T(lib()['v353']['nobody']['lock'], lang))
    elif several:
        # the people of a tag count one by one (three pack men are three people)
        out.append(fill(T(C4['count'], lang), n=num(n_people), list=jn.join(items)))
    elif len(named) == 1:
        out.append(fill(T(K['one'], lang), who=sc.label(named[0])))
    elif named:
        nn = len(named)
        if lang == 'en' and nn < len(L['words']['numbers']):
            nn = L['words']['numbers'][nn]
        out.append(fill(T(K['count'], lang), n=nn, list=(', ' if lang == 'en' else '、').join(sc.label(p) for p in named)))
    for p in bg_groups:
        out.append(fill(T(K['group'], lang), tag=sc.label(p), count=sc.P(p).get('count', 20)))
    for p in several:
        gl = group_lock(sc, p, beats) if p in fg_groups else ''
        out.append(gl or fill(T(C4['several'], lang), tag=sc.label(p), count=num(people_count(sc, p)[0]), noun=people_count(sc, p)[1]))
    # no "@a stays on @b 's left" (the order is per set-up, written in WHERE); presence per
    # shot when it changes, and who comes in and goes out when
    out.extend(presence_locks(sc, beats))
    state = sc.spec.get('state') or {}
    for p in named:
        P = sc.P(p)
        cos = None
        if state.get(p) and (P.get('states') or {}).get(state[p]):
            cos = (P['states'][state[p]]).get('costume')
        cs = (sc.spec.get('costume') or {}).get(p)
        if not cos and cs and (P.get('costumes') or {}).get(cs):
            cos = P['costumes'][cs].get('tag') or P['costumes'][cs].get('text')
        cos = cos or P.get('costume')
        if cos:
            off = costume_off(sc, p, sc.T(cos))
            if off:
                # an act of the clip takes a worn item off: the lock holds the item only until that second
                subj = {'he': 'he', 'she': 'she', 'it': 'it'}.get(P.get('pronoun') or 'they', 'they') if lang == 'en' else sc.pron(p, 'obj')
                out.append(fill(T(K['costume_off'], lang), who=sc.label(p), costume=sc.T(cos).rstrip('.。'), t=fmt_t(off[1]),
                                item=off[0], pron=subj, off='摘' if re.search('[帽镜表链环巾罩]$', off[0]) else '脱'))
            else:
                out.append(fill(T(K['costume'], lang), who=sc.label(p), costume=sc.T(cos).rstrip('.。')))
        if P.get('anatomy') and not sc.is_animal(p):
            an_ = ('; ' if lang == 'en' else '；').join(c for c, _, _ in anatomy_clauses(sc, p, P['anatomy']))
            if an_:
                out.append(fill(T(K['anatomy'], lang), who=sc.label(p), anatomy=an_))
        elif P.get('anatomy'):
            out.append(fill(T(K['anatomy'], lang), who=sc.label(p), anatomy=sc.T(P['anatomy']).rstrip('.。')))
    rows = []
    for key, pv in sorted(sc.props.items(), key=lambda kv: kv[0]):
        th = sc.things.get(key) or {}
        hd = holder(sc, key, len(beats) - 1)
        hold = fill(T(K['holder'], lang), who=sc.label(hd), hand=sc.hand(hd)) if hd else ''
        pl_ = prop_place(sc, key, sc.dur - 0.01)
        if pl_:
            hold = fill(T(lib()['v40_auto']['props']['lock_place'], lang), where=pl_)    # the state row's place
        cnt = '' if mass_thing(th) else th.get('count', 1)      # a mass or a handful takes no exact count
        tg = sc.label(key)
        if cnt == '':
            pass
        elif lang == 'en':
            nums = L['words']['numbers']
            cnt = nums[cnt] if isinstance(cnt, int) and 0 <= cnt < len(nums) else cnt
            tg = re.sub(r'^(?:the|a|an)\s+', '', tg)
        else:
            cnt = ZG.count_phrase(tg, cnt, th.get('mw'))      # the thing's own measure word
        out.append(fill(T(K['prop' if cnt != '' else 'prop_nocount'], lang), count=cnt, tag=tg, holder=hold))
        st = pv.get('states') if isinstance(pv, dict) else None
        if st:
            ST = L['states']
            cells = []
            for j, r in enumerate(st):
                if len(r) >= 3:
                    stw, whw = state_words(sc, key, j, r)
                    cells.append(fill(T(ST['cell' if stw else 'cell_where'], lang), state=stw, a=fmt_t(r[1]), b=fmt_t(r[2]), where=whw))
            rows.append(fill(T(ST['row'], lang), tag=sc.label(key), cells=('; ' if lang == 'en' else '；').join(cells)))
    if rows:
        # in Chinese one sentence per thing, never a mid-dot list
        out.append(fill(T(L['states']['table'], lang), rows=(' · ' if lang == 'en' else '。').join(rows)))
    key = sc.place.get('accent_lock')
    if sc.newlight:
        G = L['light_gen']
        LT = card_light(sc)
        k = LT['key']
        st = G['sources'][k['type']]
        srcn = _tx(k.get('what'), lang) or _tx(st['name'], lang)
        colour = _tx(k.get('colour'), lang) or _tx(st['colour'], lang)
        toward = _tx(k.get('toward'), lang) or srcn
        ak = (LT.get('air') or {}).get('kind')
        if ak == 'breath' and not is_cold(sc):
            ak = None
        air_short = _tx((G['air'].get('short') or {}).get(ak), lang) if ak else ''
        if ak and not air_short:
            air_short = {'dust': ('the dust', '灰尘'), 'haze': ('the haze', '薄雾'), 'fog': ('the fog', '雾'), 'mist': ('the mist', '薄雾'),
                         'steam': ('the steam', '蒸汽'), 'smoke': ('the smoke', '烟'), 'rain': ('the rain', '雨'),
                         'snow': ('the snow', '雪'), 'seed': ('the seed fluff', '草籽绒毛'), 'spray': ('the spray', '水花'),
                         'breath': ('the breath', '呼出的白气')}.get(ak, ('', ''))[0 if lang == 'en' else 1]
        tail = _fmt(_tx(G['locks']['air_tail'], lang), air_short=air_short) if air_short else ''
        if toward == srcn:
            out.append(_fmt(_tx(G['locks']['accent_lock'], lang), toward=srcn, src=('it' if lang == 'en' else '它'), colour=colour, air_tail=tail))
        else:
            out.append(_fmt(_tx(G['locks']['accent_lock'], lang), toward=toward, src=srcn, colour=colour, air_tail=tail))
        second = light_second(LT, lang)[0] or (light_bounce(LT, lang) if LT.get('bounce') else '')    # 4.0.2
        if second:
            out.append(_fmt(_tx(G['locks']['second_lock'], lang), second=second))
    elif key:
        out.append(sc.T(key))
    elif sc.place.get('key') and not sc.place.get('sun'):
        out.append(fill(T(K['light'], lang), key=sc.T(sc.place['key'])))
    if sc.place.get('era') or sc.bible.get('era'):
        out.append(fill(T(K['era'], lang), era=sc.T(sc.place.get('era') or sc.bible.get('era'))))
    for f in sc.far:
        pass
    out.append(offcentre_lock(sc, beats, T(lib()['v353']['nobody']['offcentre'] if sc.nobody else K['offcentre'], lang)))
    if not sc.nobody:
        if any(onscreen_speakers(b) for b in beats):     # a wordless scene: FORMAT already closes the mouths
            # one mouth lock instead of "the speaker's eyes are sharp …" and the per-shot
            # "listens, mouth naturally closed"
            out.append(AC.mouth_lock(lang))
        if any(any(b.line_vo or []) for b in beats):
            out.append(T(lib()['v40_auto']['vo']['lock'], lang))     # 4.0 B34
    if humans and not sc.nobody:
        out.extend(eye_locks(sc, humans))      # 4.0 B52/B11
        out.append(T(K['faces'], lang))
    if animals:
        out.append(fill(T(A5['lock'], lang), list=jn.join(sc.label(p) for p in animals)))
    for extra in (sc.bible.get('locks') or {}).get(lang, []) if isinstance(sc.bible.get('locks'), dict) else []:
        out.append(extra)
    # the no-subtitles policy is stated once at the top (SOUND1) and once in the tail (SOUND), not
    # a third time in LOCKS
    return '\n'.join(out)


def counted_group(sc, p):
    """a group the count holds exactly: a `count` written in the bible or spec (a sheet or `foreground`
    keeps the 4.0 rule even without one)."""
    P = sc.P(p)
    c = P.get('count')
    c = int(c.strip()) if isinstance(c, str) and c.strip().isdigit() else c
    return (isinstance(c, int) and not isinstance(c, bool) and c >= 1) or bool(P.get('sheet') or P.get('foreground'))


def background_people(sc, beats, bg_groups):
    """the people the count stands apart from, in the background, in words: the groups of about
    20 and the place's own crowd (a `crowd` on the place or a crowd beat). '' when there are none."""
    P4 = lib()['p402']
    out = [sc.label(p) for p in bg_groups]
    if sc.place.get('crowd') or any(b.type == 'crowd' for b in beats):
        out.append(T(P4['crowd_bg'], sc.lang))
    return (', ' if sc.lang == 'en' else '、').join(out)


def group_lock(sc, p, beats):
    """the count lock of a group names its members (the bible's anchor, else its design) and the
    spot they share, so the model draws exactly them there and no one more."""
    P = sc.P(p)
    lang = sc.lang
    P4 = lib()['p402']
    n, noun = people_count(sc, p)
    nn = num_word(n, lang)
    members = (sc.T(P.get('anchor')) or sc.T(P.get('design')) or '').strip().rstrip('.。')
    spot = ''
    blk = sc.blk
    if blk and p in blk.tags:
        for b in beats:
            st = blk.at(p, max(float(b.ts), 0.0) + 0.01)
            if st['present'] and st['xy']:
                spot = blk._loc(st['xy'], st['spot']) or ''
                break
    if not members:
        return ''
    key = 'group_lock_at' if spot else 'group_lock'
    return fill(T(P4[key], lang), tag=sc.label(p), count=nn, noun=noun, members=members, spot=spot)


HAND_SIDE_EN = re.compile(r"\b(his|her|their|(@[A-Za-z0-9_]+) 's)\s+(?:open\s+|own\s+)?(left|right)\s+(hand|fist|palm)\b", re.I)
HAND_SIDE_ZH = re.compile(r'(@[A-Za-z0-9_]+|他|她)\s*的?(左|右)(手|拳|掌)')


def hand_rule(sc, b, do):
    """F-OWNSIDE hand rule: a hand side in the beat's words stays for a one-armed person, and when that
    hand shows on the screen side of the person or thing it reaches toward; otherwise it becomes "the hand nearer @x"
    (靠近@x的那只手), with a NOTE."""
    blk = sc.blk
    if not do or not blk or b.setup not in blk.setups:
        return do
    present = [p for p in blk.present(b.ts, max(b.te, b.ts + 0.01)) if p in sc.people]
    lang = 'zh' if RX['han'].search(do) else 'en'
    rx = HAND_SIDE_ZH if lang == 'zh' else HAND_SIDE_EN

    def owner_of(m):
        w = m.group(2) if lang == 'en' else m.group(1)
        if w and w.startswith('@'):
            return w if w in present else None
        kind = PRON_KIND.get((m.group(1) if lang == 'en' else m.group(1)).lower())
        cand = [p for p in present if (sc.P(p).get('pronoun') or 'they') == kind]
        if b.who in cand:
            return b.who
        return cand[0] if len(cand) == 1 else None

    def rep(m):
        who = owner_of(m)
        if not who or sc.one_armed(who) or who not in blk.tags:
            return m.group(0)
        side = (m.group(3) if lang == 'en' else {'左': 'left', '右': 'right'}[m.group(2)]).lower()
        toward = b['with'] if who == b.who else b.who
        if not toward or toward not in blk.tags:
            return m.group(0)
        ok, words = blk.hand_check(b.setup, who, side, blk_mid(sc, b, who), toward)
        if ok or not words:
            return m.group(0)
        sc.fixes.append(('shot %d do' % (b.i + 1), 'F-OWNSIDE', m.group(0), words))
        return words if lang == 'zh' else words
    return rx.sub(rep, do)


def presence_locks(sc, beats):
    """LOCKS presence lines: the entries and exits of the plan, and, when the people present change during the
    clip, how many are in the place in each run of shots."""
    blk = sc.blk
    if not blk or sc.mode != 'scene' or not beats:
        return []
    lang = sc.lang
    W = lib()['v40_int']
    out = list(blk.lock_lines())
    runs = []
    for b in beats:
        pres = tuple(p for p in blk.present(b.ts, max(b.te, b.ts + 0.01)))
        if runs and runs[-1][2] == pres:
            runs[-1][1] = b.i + 1
        else:
            runs.append([b.i + 1, b.i + 1, pres])
    if len(runs) <= 1:
        return out
    jn = ', ' if lang == 'en' else '、'
    P4 = lib()['p402']
    # animals stand apart from the people (never "exactly 3 people: @henrik, @liv, @bjorn" for
    # a dog), groups count by their members, a group of about 20 and the place's crowd stand in the background, and the
    # Chinese number takes 个人 once
    bgg = [p for p in blk.groups if not counted_group(sc, p)]
    for a, e, pres in runs:
        shots = fill(T(W['shots_one' if a == e else 'shots_span'], lang), a=a, b=e)
        if not pres:
            out.append(fill(T(W['presence_none'], lang), shots=shots))
            continue
        ppl = [p for p in pres if not sc.is_animal(p) and p not in bgg]
        ani = [p for p in pres if sc.is_animal(p)]
        bg = background_people(sc, beats, [p for p in pres if p in bgg])
        n = sum(blk.groups.get(p, 1) for p in ppl)
        if lang == 'zh':
            nw, mw = str(n), str(len(ani))
        else:
            nw = T(W['person_one'], lang) if n == 1 else fill(T(W['people_n'], lang), n=num_word(n, lang))
            mw = fill(T(P4['animals_n' if len(ani) != 1 else 'animal_one'], lang), m=num_word(len(ani), lang))
        lst = jn.join(fill(T(lib()['v40_auto']['count']['member'], lang), tag=sc.label(p), count=num_word(blk.groups[p], lang),
                           noun=people_count(sc, p)[1]) if p in blk.groups else sc.label(p) for p in ppl)
        bgw = fill(T(P4['presence_bg'], lang), bg=bg) if bg else ''
        if ani:
            out.append(fill(T(P4['presence_an'], lang), shots=shots, n=nw, m=mw, list=lst or '-', bg=bgw,
                            animals=jn.join(sc.label(p) for p in ani)))
        else:
            out.append(fill(T(P4['presence'], lang), shots=shots, n=nw, list=lst, bg=bgw))
    return out


def eyes_text(sc, p):
    """The bible `eyes` in the build language; 4.0.2: an eye colour written only in English is printed in
    Chinese from the colour table ("dark brown" -> 深棕色); a colour the table lacks is an F-LANG check naming the field."""
    v = sc.P(p).get('eyes')
    raw = sc.T(v, 'bible %s eyes' % p).strip().rstrip('.。')
    if sc.lang == 'zh' and raw and not RX['han'].search(raw):
        z = ZG.colour_zh(raw)
        if z:
            return z
        if ('bible %s eyes' % p, raw) not in sc.zh_missing:
            sc.zh_missing.append(('bible %s eyes' % p, raw))
    return raw


def eye_locks(sc, humans):
    """each person's own eye colour from the bible `eyes`, matte, the light on the skin and the lids
    around them; everyone without an `eyes` field keeps the eye colour of their picture. A light word in the colour
    ("glowing amber") is left out."""
    K = lib()['locks']
    lang = sc.lang
    out, rest = [], []
    for p in humans:
        raw = eyes_text(sc, p)
        e = re.sub(r'\b(?:glowing|glowy|bright|shining|shiny|luminous|lit|gleaming|sparkling|blazing)\s+', '', raw, flags=re.I)
        e = re.sub(r'(?:闪闪发光|发光|发亮|明亮|闪亮|亮晶晶)的?', '', e)
        if e != raw:
            sc.fixes.append(('bible %s eyes' % p, 'F-GLOW', raw, e))
        e = re.sub(r'\s+eyes?$', '', e, flags=re.I) if lang == 'en' else re.sub(r'的?眼睛$', '', e)
        if e:
            out.append(fill(T(K['eye_colour'], lang), who=sc.label(p), eyes=e))
        else:
            rest.append(p)
    if rest:
        out.append(T(K['eyes_rest'] if out else K['eyes'], lang))
    return out


# ---------------------------------------------------------------- the build

def resolve(spec, base, lang=None, out=None, carry=None, fresh=False, prev=None):
    t0 = time.perf_counter()
    lib()
    sc = Scene(spec, base, lang=lang, out=out, prev=prev, carry=carry, fresh=fresh)
    positive_pass(sc)        # F-NEG on every field that reaches the prompt, before anything reads them
    sc.surface = surface_profile(spec, sc.bible)
    sc.anatomy_shots = {}
    sc.assets = []
    sc.scale_asked = set()
    sc.end_people, sc.end_things = [], []
    sc.cue_shots = []
    sc.last_close_mode = None
    sc.dur_reason = ''
    sc._sees_noted = set()
    sc._geo = {}
    sc.blk = None
    sc.opener = None
    sc.lint_errors, sc.lint_findings, sc.lint_passes, sc.lint_excl = [], [], 0, {}
    sc.layout = str(spec.get('_layout') or spec.get('layout') or 'A').upper()
    if sc.layout not in ('A', 'B'):
        sc.layout = 'A'
    sc.head_info = None
    if not sc.place:
        sc.asks.append(('Where does the scene play: which place card?', 'an unnamed place with two set-ups'))
    m = choose_mode(sc, spec)
    sc.mode = m
    if m == 'pass' and pass_own_refs(sc):
        sc.asks = [q for q in sc.asks if not str(q[0]).startswith('Where does the scene play')]
    if m == 'pass' and isinstance(spec.get('brief'), str):
        # a passed-through brief stays in its own language, and so does the whole prompt (3.5.3, the 3.4 form: 3.5.1's
        # Chinese map around an English brief lost T5 in)
        bl = 'zh' if len(RX['han'].findall(spec['brief'])) * 3 > len(spec['brief']) else 'en'
        if sc.lang_explicit and bl != sc.lang:
            sc.tips.append('pass mode: the brief is %s, so the whole prompt is %s.' % (
                'Chinese' if bl == 'zh' else 'English', 'Chinese' if bl == 'zh' else 'English'))
        sc.lang = bl
    if m == 'face':
        face_props(sc)
    if m == 'pass' and not spec.get('beats'):
        spec = dict(spec)
        sc.spec = spec
        spec['beats'] = [{'type': 'alone', 'who': sc.cast[0], 'do': 'brief'}] if sc.cast else [{'type': 'establish', 'do': 'brief'}]
    beats = norm_beats(sc)
    sc.beats_all = beats
    end_needs(sc)
    if m == 'face' and beats:
        f0 = beats[0].force
        f0.setdefault('angle', 'three_quarter')
        f0.setdefault('size', 'close')
        f0.setdefault('height', 'eye')
    sc.register = scene_register(sc, beats)
    reg = lib()['registers'][sc.register]
    sc.genre = spec.get('genre') if spec.get('genre') in lib()['genres'] else reg.get('genre', 'drama')
    sc.glass = spec.get('glass') if spec.get('glass') in lib()['glass'] else lib()['genres'][sc.genre].get('glass', 'spherical')
    w = spec.get('weather') if spec.get('weather') is not None else sc.place.get('weather')
    sc.weather = w if isinstance(w, dict) and w.get('kind') else None
    plan_times(sc, beats)
    for key, pv in sc.props.items():
        if isinstance(pv, dict) and pv.get('_face_kept'):
            pv['states'][0][2] = sc.dur
    # the plan, presence, the line and the views, from the resolved times
    sc.beats = beats
    blk_build(sc, beats)
    if sc.blk and not spec.get('_splits') and spec.get('quick') is not True:
        need = split_needs(sc, beats)
        if need:
            # the plan cannot shoot these beats whole with every speaker seen: build again with them
            # split (the splits are reported as F-SHOTS)
            return resolve(dict(spec, _splits=need), base, lang=lang, out=out, carry=carry, fresh=fresh, prev=prev)
    if sc.blk:
        arrive_align(sc, beats)     # a do's arrival second is the plan's
        repartner(sc, beats)
        own_side_beats(sc, beats)
        static_check(sc, beats)     # 1.3.0 B-STATIC: a scene that stands and talks is flagged
        sp2 = dict(sc.spec)
        for k in ('end', 'goal'):
            v = sp2.get(k)
            if isinstance(v, dict):
                sp2[k] = {x: osfix(sc, y, k) if x in ('en', 'zh') else y for x, y in v.items()}
            elif isinstance(v, str):
                sp2[k] = osfix(sc, v, k)
        sc.spec = sp2
        if sc.mode == 'scene' and beats and beats[0].get('opener_shot'):
            op = sc.blk.opener()
            if op and op.get('setup') in sc.setups:
                sc.opener = op
                beats[0].opener = True
                # the opener's own subject is someone in it (left to right), never a person still off
                inn = [p for p in op.get('who') or [] if p in sc.people]
                b0 = beats[0]
                if b0.who not in inn:
                    b0.who = inn[0] if inn else None
                if b0['with'] not in inn or b0['with'] == b0.who:
                    b0['with'] = next((p for p in inn if p != b0.who), None)
                # the opener's ACTION names everyone as END says them (posture, place,
                # facing, props; a continuation repeats the previous END word for word) and who comes in at their entry
                # mark; nothing in it stills the take (the camera keeps the handheld regime)
                items = sc.blk.opener_items(op)
                if items:
                    W3 = BK.lib()['v403']['words']['open_do']
                    txt = fill(W3[sc.lang], items=('；' if sc.lang == 'zh' else '; ').join(items), t=fmt_t(b0.te))
                    do = {k: lib()['v40_int']['opener_do'][k] for k in ('en', 'zh')}
                    do[sc.lang] = txt
                    b0['do'] = do
                    b0.do_c = do['en']
                    b0.do_z = do['zh']
                    b0.evs = []
                    b0.gz = {}
    # who acts toward whom, the listeners, the turns (sc.turn from the first beat with a turn,
    # DECISIONS #2)
    acting_view(sc, beats)
    if sc.av:
        ft = AC.first_turn(sc.av['beats'])
        sc.turn_preset = ft if isinstance(ft, int) else None
    # doses: breathing in quiet scenes, strong handheld in conflict and action
    types = [b.type for b in beats]
    d = []
    if 'walk_talk' in types or 'exit' in types:
        d.append('walk')
    if 'chase' in types:
        d.append('urgent')
    if 'hit' in types and any(not (blow_count(sc, b)[0] == 1 and not blow_count(sc, b)[1]) for b in beats if b.type == 'hit'):
        d.append('fight')    # the fight dose (a quarter-frame knock on every blow) only for a fight, not one blow
    if 'intimate' in types or reg.get('dose') == 'close':
        d.append('close')
    if 'crowd' in types or sc.place.get('crowd'):
        d.append('crowd')
    if not any(t in types for t in ('hit', 'chase', 'confront', 'crowd')) and sc.register in ('drama', 'love', 'intimate', 'comedy', 'voyeur'):
        d.insert(0, 'breath')
    if sc.register == 'conflict' and 'urgent' not in d and 'confront' in types:
        d.append('urgent')
    sc.doses = d
    # the lint loop's exclusions for a re-solve (shot index -> set-ups, angles, moves to avoid)
    ex = spec.get('_excl') or {}
    for b in beats:
        e = ex.get(b.i) or ex.get(str(b.i))
        if e:
            for k in ('setups', 'angles', 'moves'):
                if e.get(k):
                    b['excl_' + k] = sorted(set(b.get('excl_' + k) or []) | set(e[k]))
    solve(sc, beats)
    if sc.blk:
        move_face_events(sc, beats)      # a face event left on a back moves to the shot that sees it
        one_facing(sc, beats)            # one facing per person per shot
    if sc.blk:
        # the LINE sentence names the shots that still show its pair the other way round
        ANG_ = dict(lib()['angles'], **lib()['angles_forced'])
        sc.blk.line_except = [b.i + 1 for b in beats if b.setup in sc.blk.setups and b.angle != 'pov'
                              and sc.blk.line_inverted(b.setup, where_inputs(sc, b, ANG_[b.angle])[0], shot_hfov(sc, b))]
    # focus: at most one rack in 30 s, one late find on the first close shot (intimate, action)
    racks = 0
    for b in beats:
        bt = lib()['beats'][b.type]
        if bt.get('focus') == 'rack' and b.thing and ('prop' in b.needs or b.type == 'reveal') and racks < max(1, sc.dur // 30) \
                and not b.last and b.size in ('close', 'chest', 'tight', 'insert') and b.angle != 'pov':
            # a rack of a prop only when the beat moves the thing toward the camera, with the beat's own verb
            b.rack_verb = rack_verb(sc, b)
            if b.type != 'reveal' and not any(b.rack_verb):
                sc.fixes.append(('shot %d' % (b.i + 1), 'F-FOCUS', 'a rack to %s' % canon(b.thing_c),
                                 fill(lib()['v40_auto']['focus']['note'], thing=canon(b.thing_c))))
                continue
            b.focus = 'rack'
            racks += 1
    if sc.register in ('intimate', 'action', 'love'):
        for b in beats:
            if b.size in ('close', 'tight') and not b.focus and b.i > 0 and not b.lines:   # a speaker is sharp
                b.focus = 'late'
                break
    sc.beats = beats
    if R6.camera():
        R6.camera_plan(sc, beats)    # camera v2 only: one move per shot from what physically moves, else locked
    seen_check(sc, beats)    # a CHECK only, after every choice is made
    layout_checks(sc, beats)   # 2.4.0 (C): density, action length, cuts per 3 s, sizes (CHECK only)
    no_guess_checks(sc)      # CineDance 1.2: camera style unset, light type against its words, framing foregrounds
    if sc.mode == 'scene':
        repeat_check(sc, beats)
    prop_state_check(sc, beats)
    acting_checks(sc)        # advice only
    smile_spec_checks(sc)    # 2.3.2 (21.11): smile and laugh words outside a beat's own fields (CHECK only)
    rights_checks(sc)        # 2.0.2: adults only, no brands (CHECK only)
    dur_check(sc)            # 2.0.2: a clip over 30 s in one generation
    leak_checks(sc)          # 4.0.2 (P)
    if R6.speech():
        R6.speech_checks(sc)     # line text, damping words and voice advice (CHECK only)
    else:
        voice_checks(sc)         # 2.2.0: the bible voices of everyone in the scene, with or without a line
        how_damp_checks(sc)      # 2.3.2 (21.11): damping words in a delivery (the acting skill's list)
    lang_check(sc)           # 4.0
    sc.assets = getattr(sc, 'assets', None) or []
    questions(sc, beats)
    assets(sc, beats)
    sc.t_solve = time.perf_counter() - t0
    return sc


_PLACE_TEXT = ('name', 'map', 'ground', 'sky', 'sound', 'stage', 'palette', 'accent', 'key', 'bounce', 'overhead', 'lower', 'era',
               'pass_line', 'accent_lock')
_PLACE_LISTS = ('landmarks', 'glows', 'stage_near', 'openings', 'glass', 'mirrors')
_SETUP_TEXT = ('behind', 'opening', 'glass', 'mirror', 'lower', 'landmark', 'text')
VOICE_DAMP_EN = re.compile(r'\b(?:flat|level|even|monotone|low|quiet|quietly|soft|softly|calm|calmly|slow|slowly|unhurried|cold|'
                           r'coldly|dry|dryly|hushed|muted|never raised|word by word)\b', re.I)
VOICE_DAMP_ZH = re.compile(r'低沉|低声|轻声|小声|轻柔|平静|平稳|平淡|缓慢|慢吞吞|冷淡|冷冷|淡淡|干涩|干巴巴|不慌不忙|从不抬高')


def voice_checks(sc):
    """2.2.0 CHECK S-VOICE: a bible voice of someone in the scene with a damping word ("low, dry", "calm alto",
    "unhurried"; the higgsfield-acting-director-skill list), flagged whether or not they speak here, so the bible is fixed once: a voice
    is the language and the accent with its markers, the age and at most one timbre phrase (the acting skill's voice
    line), and a damping word flattens every line it voices."""
    if getattr(sc, 'mode', 'scene') != 'scene':
        return
    for p in list(sc.cast) + list(sc.extras):
        P = sc.P(p)
        if not P.get('voice'):
            continue
        en, zh = T(P.get('voice'), 'en') or '', T(P.get('voice'), 'zh') or ''
        # the English voice decides when there is one (低沉 is also "deep", a timbre)
        hits = sorted({m.group(0).lower() for m in VOICE_DAMP_EN.finditer(en)}) if en else \
            sorted({m.group(0) for m in VOICE_DAMP_ZH.finditer(zh)})
        if hits:
            f = ('bible %s voice' % p, 'S-VOICE', '%s: the bible voice "%s" carries damping words (%s) that flatten every line '
                 'it voices; a voice is the language and the accent with its markers, the age and at most one timbre phrase: '
                 'rewrite it in the bible or the spec\'s `people` (the prompt prints the voice as written whenever %s speaks)'
                 % (p, en or zh, ', '.join('"%s"' % h for h in hits), p))
            if f not in sc.checks:
                sc.checks.append(f)


# 2.3.2 (21.11): the damping words of a delivery, one list with higgsfield-acting-director-skill (SKILL.md, Lines;
# its builder's DAMP): the adverbs and the phrases anywhere in `how`; an adjective only where it is the voice: right
# after the speech act ("says it low"), as a segment of its own ("tells her, slow and low"), or beside a voice noun
# ("in a low voice", "slow, weighted delivery"), so the business passes ("her hands flat on the counter", "over the
# cold coffee", "even now", "a low table")
_DAMP_ADJ = r'(?:flat|level|even|monotone|low|quiet|soft|calm|slow|cold|dry|unhurried)'
HOW_DAMP_EN = re.compile(
    r'\b(?:quietly|softly|calmly|slowly|coldly|dryly|drily|flatly|evenly|levelly|monotonously|unhurriedly)\b'
    r'(?!\s+(?:lit|spaced|set|placed|stacked|spread|laid|folded|poured|\w+ed)\b)|'
    r'\b(?:monotone|word by word|every word clear|every word|never raised|at an? (?:even|slow|level|steady) pace)\b|'
    r'\b' + _DAMP_ADJ + r'\b(?:[\s,]+(?:and\s+)?[\w-]+){0,2}?\s+(?:voice|tone|delivery|register|murmur|pitch)\b|'
    r'\b(?:voice|tone|delivery)\s+(?:is\s+|stays\s+|kept\s+|held\s+)?' + _DAMP_ADJ + r'\b', re.I)
HOW_DAMP_TAIL = re.compile(r'\b' + _DAMP_ADJ + r'(?:\s+and\s+' + _DAMP_ADJ + r')?\s*$', re.I)
HOW_DAMP_SEG = re.compile(r'(?:(?:very|a little|a bit|too|so)\s+)?' + _DAMP_ADJ + r'(?:(?:\s+and\s+|,\s*)' + _DAMP_ADJ + r')*',
                          re.I)
HOW_DAMP_ZH = re.compile(r'轻声|低声|小声|很轻|平平|平静|平稳|平淡|缓慢|慢慢|冷冷|冷淡|干巴巴|淡淡|一字一顿|字字|每个字|从不抬高')


def how_damp_hits(text):
    """the damping words of one delivery as it prints (English or Chinese by its script)."""
    if not text:
        return []
    if re.search(r'[一-鿿]', text):
        return list(dict.fromkeys(m.group(0) for m in HOW_DAMP_ZH.finditer(text)))
    hits = [m.group(0).lower() for m in HOW_DAMP_EN.finditer(text)]
    segs = re.split(r'\s*[,;:—]\s*', text.strip())
    m = HOW_DAMP_TAIL.search(segs[0]) if segs else None
    if m:
        hits.append(m.group(0).strip().lower())
    for s in segs[1:]:
        if HOW_DAMP_SEG.fullmatch(s.strip()):
            hits.append(s.strip().lower())
    return list(dict.fromkeys(hits))


def how_damp_checks(sc):
    """2.3.2 (21.11) CHECK S-DAMP under speech v1 (v2 has its own): a line's delivery (`how` of the line or the beat),
    on the side this build prints, with a damping word of the higgsfield-acting-director-skill list flattens the line; the
    delivery prints as written. Pass mode has no deliveries of its own."""
    if getattr(sc, 'mode', 'scene') == 'pass':
        return
    for i, b in enumerate(sc.spec.get('beats') or []):
        if not isinstance(b, dict):
            continue
        hows = []
        if b.get('how') is not None:
            hows.append(('beats[%d].how' % i, b.get('how')))
        say = b.get('say')
        items = say if isinstance(say, list) else ([say] if isinstance(say, dict) else [])
        for j, it in enumerate(items):
            if isinstance(it, dict) and it.get('how') is not None:
                hows.append(('beats[%d].say%s.how' % (i, '[%d]' % j if isinstance(say, list) else ''), it.get('how')))
            elif isinstance(it, (list, tuple)) and len(it) >= 3 and isinstance(it[2], (str, dict)):
                hows.append(('beats[%d].say[%d][2]' % (i, j), it[2]))
        for where, h in hows:
            txt = T(h, sc.lang) if isinstance(h, (str, dict)) else ''
            hits = how_damp_hits(txt)
            if hits:
                f = (where, 'S-DAMP', '"%s": damping words (%s) flatten the line; write the speech act + one live colour '
                     '(warmly, sharply, wearily, briskly, urgently, nervously) + the cause or the business, and keep '
                     'restraint in the face and hands ("the voice cracking on \'home\'"); volume only when needed ("barely '
                     'above a whisper")' % (txt[:120], ', '.join('"%s"' % x for x in hits)))
                if f not in sc.checks:
                    sc.checks.append(f)


def smile_spec_checks(sc):
    """2.3.2 (21.11) CHECK F-SMILE on the acting fields outside a beat's own (acting.py checks those): each person's
    `want`, `hides` and task, the `direction`, the last frame, a beat's `end` and a line's delivery, as the
    higgsfield-acting-director-skill builder checks them: a smile word never; a laugh word only in the laugh beat (a laugh
    in that beat's `by`, `leak` or `turn.by`)."""
    if getattr(sc, 'mode', 'scene') == 'pass':
        return
    spec = sc.spec
    got = []
    for k in ('want', 'hides'):
        if isinstance(spec.get(k), dict):
            for who, v in spec[k].items():
                got.append(('%s.%s' % (k, who), v, False))
    if isinstance(spec.get('tasks'), dict):
        for who, tk in spec['tasks'].items():
            if isinstance(tk, dict):
                for k, v in tk.items():
                    if k != 'against':
                        got.append(('tasks.%s.%s' % (who, k), v, False))
    for k in ('direction', 'end'):
        if spec.get(k) is not None:
            got.append((k, spec.get(k), False))
    for i, b in enumerate(spec.get('beats') or []):
        if not isinstance(b, dict):
            continue
        tn = b.get('turn') if isinstance(b.get('turn'), dict) else {}
        laugh = any(AC.laugh_only(x) for x in (b.get('by'), b.get('leak'), tn.get('by')) if isinstance(x, (str, dict)))
        if b.get('end') is not None:
            got.append(('beats[%d].end' % i, b.get('end'), laugh))
        say = b.get('say')
        items = say if isinstance(say, list) else ([say] if isinstance(say, dict) else [])
        for j, it in enumerate(items):
            if isinstance(it, dict) and it.get('how') is not None:
                got.append(('beats[%d].say%s.how' % (i, '[%d]' % j if isinstance(say, list) else ''), it.get('how'), laugh))
            elif isinstance(it, (list, tuple)) and len(it) >= 3 and isinstance(it[2], (str, dict)):
                got.append(('beats[%d].say[%d][2]' % (i, j), it[2], laugh))
    for where, v, laugh in got:
        if not isinstance(v, (str, dict)):
            continue
        sw = AC.smile_only(v)
        lw = [] if (sw or laugh) else AC.laugh_only(v)
        if sw:
            f = (where, 'F-SMILE', 'a smile word (%s): in any field it renders as a grin; write the face event in a close-up '
                 '("the outer corners of her eyes crease") or an act of welcome with the hands' % ', '.join(dict.fromkeys(sw)))
        elif lw:
            f = (where, 'F-SMILE', 'a laugh word (%s) outside the laugh beat: it renders as a grin; a laugh the scene asks '
                 'for is a ladder in the beat whose act is the laugh, in a close-up' % ', '.join(dict.fromkeys(lw)))
        else:
            continue
        if f not in sc.checks:
            sc.checks.append(f)


_PERSON_TEXT = ('name', 'tag', 'ref', 'costume', 'anatomy', 'anatomy_far', 'cloth', 'staging', 'voice', 'design', 'eyes')


def wrong_lang(v, lang):
    """The text a field prints in this build when it is written only in the other language, else ''.
    Quoted lines, {lines} and @tags do not count; a capitalised name ("Teo") is not English text."""
    if not v or not isinstance(v, (str, dict)):
        return ''
    t = T(v, lang)
    if not isinstance(t, str) or not t:
        return ''
    probe = RX['zh_keep'].sub(' ', t)
    if lang == 'zh':
        bad = re.search(r'(?<![A-Za-z])[a-z][a-z\-]+\b', probe) and not RX['han'].search(probe)
    else:
        bad = RX['han'].search(probe) and not re.search(r'[A-Za-z]{2,}', probe)
    return t if bad else ''


def lang_check(sc):
    """every free-text field the prompt prints, checked against the build language when the spec is read.
    A field written only in the other language is an F-LANG CHECK that names the field (an agent translates it and
    rebuilds; the spoken lines are never checked)."""
    lang = sc.lang
    F = lib()['fixes']['F-LANG']
    items = []

    def add(path, v):
        if isinstance(v, (str, dict)) and v:
            items.append((path, v))

    def lang_dicts(path, node):
        if isinstance(node, dict):
            if ('en' in node or 'zh' in node) and all(isinstance(node.get(k), (str, type(None))) for k in ('en', 'zh')):
                add(path, {k: node[k] for k in ('en', 'zh') if k in node})
            for k, v in node.items():
                if isinstance(v, (dict, list)):
                    lang_dicts('%s.%s' % (path, k), v)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                lang_dicts('%s[%d]' % (path, i), v)
    sp = sc.spec
    pl = sc.place
    p = sp.get('place')
    pre = 'place' if not isinstance(p, str) or p not in (sc.bible.get('places') or {}) else 'bible places.%s' % p
    if isinstance(p, str) and pre == 'place':
        add('place', p)
    else:
        for k in _PLACE_TEXT:
            if k == 'accent' and isinstance(pl.get(k), dict) and 'what' in pl[k]:
                add('%s.accent.what' % pre, pl[k]['what'])
            else:
                add('%s.%s' % (pre, k), pl.get(k))
        for k in _PLACE_LISTS:
            for i, x in enumerate(pl.get(k) if isinstance(pl.get(k), list) else []):
                add('%s.%s[%d]' % (pre, k, i), x)
        for k, su in (pl.get('setups') if isinstance(pl.get('setups'), dict) else {}).items():
            if isinstance(su, dict):
                add('%s.setups.%s' % (pre, k), {x: su[x] for x in ('en', 'zh') if isinstance(su.get(x), str)})
                for x in _SETUP_TEXT:
                    add('%s.setups.%s.%s' % (pre, k, x), su.get(x))
                for i, x in enumerate(su.get('near') if isinstance(su.get('near'), list) else []):
                    add('%s.setups.%s.near[%d]' % (pre, k, i), x)
        if isinstance(pl.get('light'), dict):
            lang_dicts('%s.light' % pre, pl['light'])
    # 2.0.2: `brief` is never checked: a passed-through brief sets the language itself, and in a scene or face
    # build the brief is never printed
    for k in ('goal', 'end'):
        add(k, sp.get(k))
    for t, w in (sp.get('want') if isinstance(sp.get('want'), dict) else {}).items():
        add('want.%s' % t, w)
    for i, f in enumerate(sp.get('far') or []):
        if isinstance(f, dict):
            add('far[%d].task' % i, f.get('task'))
            add('far[%d].patch' % i, f.get('patch'))
    for i, b in enumerate(sp.get('beats') or []):
        if not isinstance(b, dict) or b.get('do') == 'brief':
            continue
        for k in ('do', 'feel', 'end', 'how', 'target', 'sfx'):
            add('beat %d %s' % (i + 1, k), b.get(k))
        if isinstance(b.get('thing'), dict) or (isinstance(b.get('thing'), str) and b.get('thing') not in sc.things):
            add('beat %d thing' % (i + 1), b.get('thing'))
    state = sp.get('state') if isinstance(sp.get('state'), dict) else {}
    costume = sp.get('costume') if isinstance(sp.get('costume'), dict) else {}
    for t in dict.fromkeys(sc.cast + sc.extras + [f['who'] for f in sc.far]):
        P = sc.P(t)
        for k in _PERSON_TEXT:
            add('%s.%s' % (t, k), P.get(k))
        S = (P.get('states') or {}).get(state.get(t)) if isinstance(P.get('states'), dict) else None
        if isinstance(S, dict):
            add('%s.states.%s.text' % (t, state.get(t)), S.get('text'))
        C = (P.get('costumes') or {}).get(costume.get(t)) if isinstance(P.get('costumes'), dict) else None
        if isinstance(C, dict):
            add('%s.costumes.%s.text' % (t, costume.get(t)), C.get('text'))
    for key, pv in sc.props.items():
        th = sc.things.get(key) or {}
        if lang == 'zh' and not any(isinstance(th.get(x), dict) and th[x].get('zh') for x in ('tag', 'name')) \
                and not RX['han'].search(T(th.get('tag') or th.get('name') or '', 'zh')):
            sc.checks.append(('props.%s' % key, 'F-LANG', fill(F['check_key'], text=sc.label(key), key=key)))
        for x in ('name', 'tag', 'design', 'physics', 'weight', 'scale'):
            add('things.%s.%s' % (key, x), th.get(x))
        for j, r in enumerate((pv.get('states') or []) if isinstance(pv, dict) else []):
            if isinstance(r, list) and r:
                add('props.%s.states[%d] state' % (key, j), r[0])
                if len(r) > 3:
                    add('props.%s.states[%d] where' % (key, j), r[3])
    if isinstance(sc.bible.get('style'), (str, dict)):
        add('bible style', sc.bible.get('style'))
    seen = set()
    place_en = []
    for path, v in items:
        t = wrong_lang(v, lang)
        if t and path not in seen:
            seen.add(path)
            if lang == 'zh' and (path == pre or path.startswith(pre + '.')):
                place_en.append(path)       # 2.3.2: the place plan in English: one NOTE below, never a CHECK per field
                continue
            sc.checks.append((path, 'F-LANG', fill(F['check_' + lang], text=_short(t, 60).strip('"'))))
    if place_en:
        sc.tips.append('F-LANG: the place plan is in English only, so it prints in English inside the Chinese prompt (%d '
                       'field%s: %s); a plan from higgsfield-location-skill is written in English. For an all-Chinese '
                       'prompt give these fields as {"en": ..., "zh": ...}, or build with --lang en'
                       % (len(place_en), '' if len(place_en) == 1 else 's', ', '.join(place_en[:8]) + (' …' if len(place_en) > 8 else '')))


def place_en_texts(sc):
    """2.3.2: a Chinese build's place texts printed in English (the place plan written in English only, as
    higgsfield-location-skill writes it): (the texts, their Latin words). Cached per scene."""
    got = getattr(sc, '_place_en', None)
    if got is None:
        texts = set()
        if sc.lang == 'zh' and isinstance(sc.place, dict):
            for _, t in _place_leaves(sc.place, '', 'zh', []):
                if re.search(r'[A-Za-z]', t) and not RX['han'].search(t):
                    texts.add(t)
        words = {w.lower() for t in texts for w in re.findall(r"[A-Za-z][A-Za-z'-]*", t)}
        got = sc._place_en = (texts, words)
    return got


MODES = ('pass', 'face', 'scene')


def single_shot_brief(text):
    """A complete single-shot brief: it gives the frame (one shot that stays: "stay on her face", "one take"), the events
    (two sentences or more) and no cut (no second heading, no "cut to", no reverse)."""
    if not text:
        return False
    t = canon(text) if isinstance(text, dict) else str(text)
    if not RX['ss_frame'].search(t) or RX['ss_multi'].search(t):
        return False
    if len(RX['ss_heading'].findall(t)) > 1:
        return False
    sentences = [x for x in re.split(r'[.!?。！？\n]+', t) if len(x.strip()) > 3]
    return len(sentences) >= lib()['v351']['single_shot']['min_sentences']


def choose_mode(sc, spec):
    """a complete single-shot brief is passed through (pass): 3.4's verbatim 536-character brief won,
    where the built face lost the phone and the step into the rain. `force: {"mode": ...}` wins over everything."""
    f = spec.get('force') if isinstance(spec.get('force'), dict) else {}
    rb = [x for x in (spec.get('beats') or []) if isinstance(x, dict)]
    asked = spec.get('mode') if spec.get('mode') in MODES else None
    if f.get('mode') in MODES:
        return f['mode']
    brief = spec.get('brief')
    # 4.0 B48 (P1 G08: the brief's words "close" and "hold" switched a spec with beats to pass mode): pass mode only on
    # mode: pass, or a brief with no beats
    if asked:
        return asked
    if brief and not rb:
        return 'pass'
    if brief and single_shot_brief(brief):
        sc.fixes.append(('FORMAT', 'F-MODE', 'a single-shot brief with beats', 'built from the beats (pass mode only on mode: pass '
                                                                              'or a brief with no beats)'))
    if len(sc.cast) == 1 and len(rb) <= 2 and not sc.extras and all(x.get('type', 'alone') in ('talk', 'listen', 'alone', 'reveal', 'intimate') for x in rb) \
            and rb and not any(x.get('with') for x in rb):
        return 'face'
    return 'scene'


def face_props(sc):
    """Face mode is one shot: a prop keeps one state and stays in the hand for the whole shot. The state kept is the longest one that holds the prop in view."""
    for key, pv in list(sc.props.items()):
        if not isinstance(pv, dict):
            continue
        rows = [r for r in (pv.get('states') or []) if isinstance(r, (list, tuple)) and len(r) >= 3
                and isinstance(r[1], (int, float)) and isinstance(r[2], (int, float))]
        if len(rows) > 1:
            def away(r):
                w = canon(r[3]) if len(r) > 3 else ''
                wz = T(r[3], 'zh') if len(r) > 3 else ''
                return bool(RX['putaway_en'].search(w) or RX['putaway_zh'].search(wz) or
                            re.search(r'\b(?:under|in(?:to)?) (?:the |her |his |their )?(?:[\w-]+ )?(?:belt|pocket|bag|coat|jacket)\b', w, re.I))
            keep = [r for r in rows if not away(r)] or rows
            best = max(keep, key=lambda r: (r[2] - r[1], -r[1]))
            pv = dict(pv)
            pv['states'] = [[best[0], 0, 9999, best[3] if len(best) > 3 else '']]
            pv['_face_kept'] = True
            sc.props[key] = pv
            sc.fixes.append(('props %s' % key, 'F-PROP', '%d states inside the one shot' % len(rows),
                             'one state for the whole shot: %s' % canon(best[0])))
        for i, b in enumerate(sc.spec.get('beats') or []):
            ch = ((b.get('props') or {}) if isinstance(b, dict) else {}).get(key)
            if isinstance(ch, dict) and 'holder' in ch and ch['holder'] != pv.get('holder'):
                sc.fixes.append(('beat %d props' % (i + 1), 'F-PROP', '%s to %s' % (key, ch['holder']),
                                 '%s stays with %s for the whole shot' % (key, pv.get('holder'))))


def face_prop_text(sc, text, where, kind, who_tag):
    """A clause that puts the held prop away becomes the prop lowered and still held (face mode, F-PROP)."""
    if not text:
        return text
    lang = 'zh' if RX['han'].search(text) else 'en'
    V5 = lib()['v351']['face']
    out = text
    for key, pv in sc.props.items():
        h = pv.get('holder') if isinstance(pv, dict) else None
        if not h:
            continue
        th = sc.things.get(key) or {}
        names = [key] + [T(th.get(k), lg) for k in ('tag', 'name') for lg in ('en', 'zh')]
        heads = set()
        for n in names:
            n = (n or '').strip()
            if not n:
                continue
            if RX['han'].search(n):
                heads.add(n)
            else:
                ws = re.findall(r'[a-z]+', n.lower())
                if ws:
                    heads.add(ws[-1])
        seps = r'([;；。])' if kind == 'do' else r'([,，;；。])'
        pieces = re.split(seps, out)
        for k in range(0, len(pieces), 2):
            seg = pieces[k]
            if not RX['putaway_' + lang].search(seg):
                continue
            low = seg.lower()
            if not (any(hd in low or hd in seg for hd in heads) or re.search(r'\bit\b|它', low)):
                continue
            hand = sc.hand(h)
            W = lib()['words']['pron']
            pos = W.get(sc.P(h).get('pronoun') or 'they', W['they'])['pos']
            new = fill(T(V5['prop_' + kind], lang), who=sc.label(h), thing=sc.label(key) if lang == sc.lang else T(th.get('tag') or th.get('name') or key, lang),
                       hand=hand if lang == sc.lang else T(lib()['words']['hand'], lang), pos=pos)
            lead = re.match(r'\s*', seg).group(0)
            pieces[k] = lead + new
        new_out = ''.join(pieces)
        if new_out != out:
            sc.fixes.append((where, 'F-PROP', out, new_out))
            out = new_out
    return out


def en_text(x, fallback):
    """English for the report: the en text, else the fallback (a tag or a key), never the Chinese."""
    t = T(x, 'en')
    return t if t and not RX['han'].search(t) else fallback


def en_name(sc, p):
    """A person's name in the report (the report and its ASSET lines are English)."""
    return en_text(sc.P(p).get('name'), p.lstrip('@').replace('_', ' ').capitalize())


def assets(sc, beats):
    """The pictures to make before the first take: the card's picture beats an
    attached sheet, and a sheet beats the words."""
    A = lib()['assets']
    state = sc.spec.get('state') or {}
    costume = sc.spec.get('costume') or {}
    for p in sc.cast + sc.extras:
        P = sc.P(p)
        cs = costume.get(p)
        # a costume or state the bible defines is attached, so its ASSET comes from the inventory (assets_attached)
        if cs and cs not in (P.get('costumes') or {}):
            sc.assets.append(fill(A['costume'], who=p, name=cs))
        st = state.get(p)
        if st and st not in (P.get('states') or {}):
            sc.assets.append(fill(A['state'], who=p, name=st))
    sheeted = {p for p in sc.cast if sc.P(p).get('sheet') or p.startswith('@')}
    A5 = lib()['v351']['assets']
    have = have_inventory(sc)[0]      # a picture in the inventory needs no ASSET
    recurring = sc.spec.get('_recurring') or {}
    # every cast member without a
    # sheet gets one; an animal gets an animal sheet
    for p in sc.cast:
        P = sc.P(p)
        if P.get('kind') == 'group' or P.get('sheet') or p.startswith('@') or norm_element(p) in have:
            continue
        if sc.is_animal(p):
            sc.assets.append(fill(A5['animal'], who=en_name(sc, p)))
        elif p in recurring:
            sc.assets.append(fill(A5['recurring'], who=en_name(sc, p), parts=', '.join(recurring[p])))
        else:
            sc.assets.append(fill(A['stranger'], who=en_name(sc, p)))
    for p in sc.extras + [f['who'] for f in sc.far]:
        P = sc.P(p)
        if P.get('kind') == 'group' or P.get('sheet') or p in sc.cast or norm_element(p) in have:
            continue
        if sc.is_animal(p):
            sc.assets.append(fill(A5['animal'], who=en_name(sc, p)))
            continue
        if p in recurring:
            sc.assets.append(fill(A5['recurring'], who=en_name(sc, p), parts=', '.join(recurring[p])))
            continue
        speaks = any(l[0] == p for b in beats for l in b.lines)
        close = any(b.who == p and b.size in ('chest', 'close', 'tight') for b in beats)
        beside = any(p in (b.who, b['with']) and ({b.who, b['with']} & sheeted) for b in beats)
        if speaks or close or beside:
            sc.assets.append(fill(A['stranger'], who=en_name(sc, p)))
    if (any(b.type == 'crowd' for b in beats) or sc.place.get('crowd')) and not (sc.place.get('cards') or {}).get('crowd') \
            and sc.place.get('empty', True):
        crowd_card(sc, beats)    # the crowd card is an edit of the empty card, with its own checked prompt
    # 3.5.3 (the ring, the pad, the phone and the lamp glass held by words alone drifted, 4 of 4;: 8 of 25 slop
    # items): every story prop seen on screen without a sheet asks for one
    for key in sc.props:
        th = sc.things.get(key) or {}
        if not th.get('sheet') and norm_element(key) in have:
            sc.tips.append('the prop "%s" is in the inventory but has no `sheet` in the bible, so the prompt does not attach it; '
                           'give things.%s.sheet its tag' % (key, key))
        if th.get('sheet') or norm_element(key) in have:
            continue
        uses = any(b.thing_key == key or b.hands == key or b.look_thing == key for b in beats)
        named = any(names_in(' '.join([b.do_c or '', b.do_z or '']), thing_names(sc).get(key, [key])) for b in beats)
        if uses:
            # CineDance 1.2: a prop a shot is about drifts without its picture (the paper bag drew as a box)
            sc.fixes.append(('things.%s' % key, 'P-SHEET', 'no prop sheet',
                             'a shot is about %s and no picture holds its look: make its prop sheet and give things.%s.sheet '
                             'its tag' % (T(th.get('name') or key, 'en'), key)))
            sc.assets.append(fill(lib()['v353']['assets']['prop_needed'], thing=T(th.get('name') or key, 'en')))
        elif named or holder(sc, key, 0, at_end=False) or key in sc.end_things:
            sc.assets.append(fill(lib()['v353']['assets']['prop'], thing=T(th.get('name') or key, 'en')))
    sc.assets = list(dict.fromkeys(sc.assets))


CROWD_RX = re.compile(r"\b(?:a|the)\s+(?:crowd|throng|press|mass|stream)\s+of\s+([^,.;:]+)", re.I)
CROWD_VERB = re.compile(r"\s+(?:(?:now|still|slowly|all)\s+)?\b(?:fills?|filling|press(?:es)?|push(?:es)?|moves?|spills?|pours?|"
                        r"streams?|mills?|stands?|waits?|crowds?|surges?|packs?|jams?|lines?|throngs?|sits?|is|are|was|"
                        r"were|has|have|who|that|which)\b", re.I)


def crowd_card(sc, beats):
    """an ASSET for the crowd card and its edit prompt (sc.crowd_edit, written as <id>.crowd_edit.txt): keep
    everything of the empty card, change only the people; no new light. The crowd is the place's `crowd` text, else the
    beat's own words ("the crowd of late customers"), else a number."""
    C = lib()['v40_auto']['crowd']
    pl = sc.place
    crowd = canon(pl.get('crowd')) if isinstance(pl.get('crowd'), (str, dict)) else ''
    if not crowd:
        for b in beats:
            m = CROWD_RX.search(b.do_c or '')
            if m:
                # the noun phrase only, cut at its verb ("the crowd of late customers fills the
                # laundromat" gave "Late customers fills the laundromat now fill the space")
                crowd = CROWD_VERB.split(m.group(1), 1)[0].strip()
                break
    crowd = crowd or fill(C['crowd_default'], n=pl.get('crowd_count') or 20)
    era = canon(pl.get('era') or sc.bible.get('era'))
    sc.crowd_edit = fill(C['edit'], crowd=crowd[0].upper() + crowd[1:] if crowd else crowd,
                         era=fill(C['era'], era=era) if era else '')
    name = T(pl.get('name') or pl.get('card'), 'en') or sc.place_key or 'the place'
    card = pl.get('card')
    tag = (card or '@' + re.sub(r'\W+', '_', name).strip('_')) + '_crowd'
    if norm_element(tag) in have_inventory(sc)[0]:
        return
    sc.assets.append(fill(C['asset' if card else 'asset_words'], place=name, tag=tag, card=card or '',
                          file='%s.crowd_edit.txt' % sc.file_id))


COUNT_EN = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d{1,2})\s+((?:[a-z'-]+\s+){0,2}?"
                      r"(?:men|women|people|guards|soldiers|boys|girls|children|kids|sailors|riders|warriors|brothers|sisters|"
                      r"thugs|monks|nuns|priests|hunters|figures|riders|strangers|players|fighters|workers))\b", re.I)
COUNT_ZH = re.compile(r'([两二三四五六七八九十]|\d{1,2})\s*(?:个|名|位)')
_NUM_EN = {'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10, 'eleven': 11, 'twelve': 12}
_NUM_ZH = {'两': 2, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}


def people_count(sc, tag):
    """(how many people a tag holds, their plural noun). `count` on any tag wins; a group without a count is
    about 20; else a number at the head of the name or the reference ("the three pack men"), with a NOTE."""
    P = sc.P(tag)
    noun = lib()['v40_auto']['count']['noun_default']
    texts = [canon(P.get('name')), canon(P.get('ref'))]
    m = next((COUNT_EN.search(t) for t in texts if COUNT_EN.search(t)), None)
    if m:
        noun = m.group(2).strip()
    c = P.get('count')
    if isinstance(c, str) and c.strip().isdigit():
        c = int(c.strip())      # "count": "4" counts like 4
    if isinstance(c, int) and not isinstance(c, bool) and c >= 1:
        return c, noun
    if P.get('kind') == 'group':
        return 20, noun
    if sc.is_animal(tag):
        return 1, noun
    n = None
    if m:
        w = m.group(1).lower()
        n = int(w) if w.isdigit() else _NUM_EN.get(w)
    else:
        for t in [T(P.get('name'), 'zh'), T(P.get('ref'), 'zh')]:
            mz = COUNT_ZH.search(t or '') if RX['han'].search(t or '') else None
            if mz:
                n = int(mz.group(1)) if mz.group(1).isdigit() else _NUM_ZH.get(mz.group(1))
                break
    if n and n >= 2:
        if tag not in getattr(sc, '_count_noted', set()):
            sc._count_noted = getattr(sc, '_count_noted', set()) | {tag}
            sc.fixes.append((tag, 'F-COUNT', 'one tag', fill(lib()['v40_auto']['count']['inferred'], n=n, text=(m.group(0) if m else ''))))
        return n, noun
    return 1, noun


def num_word(n, lang):
    nums = lib()['words']['numbers']
    return nums[n] if lang == 'en' and isinstance(n, int) and 0 <= n < len(nums) else n


def norm_element(x):
    """an inventory item, a tag or a sheet name, compared without case and without the leading @."""
    return str(x).strip().lstrip('@').lower()


def have_inventory(sc):
    """(the made pictures, whether any inventory was given): spec `elements`, bible `elements`, --have."""
    if '_registry' in sc.spec:
        return {norm_element(t) for t in sc.spec['_registry']}, True
    items, given = [], False
    for src in (sc.spec.get('elements'), sc.bible.get('elements'), sc.spec.get('_have')):
        if isinstance(src, list):
            given = True
            items += [x for x in src if isinstance(x, str) and x.strip()]
    return {norm_element(x) for x in items}, given


def words_stranger(sc, p):
    """2.2.0: a stranger (`kind: stranger`, an @tag, no `sheet`) whose picture the inventory (`elements`, --have) does not
    hold is drawn by words only: kept out of the pictures, so the attached pictures keep their order. With no inventory
    given the stranger stays in the pictures (CHECK F-STRANGER says a sheet is needed)."""
    if not isinstance(p, str) or not p.startswith('@'):
        return False
    P = sc.P(p) if hasattr(sc, 'P') else {}
    if (getattr(sc, 'spec', None) or {}).get('quick') is True and P:
        # A cast key is required by acting_build. Only real supplied sheets are pictures.
        return not P.get('sheet') and p not in (sc.spec.get('elements') or [])
    if P.get('kind') != 'stranger' or P.get('sheet') or not (P.get('design') or P.get('anchor') or P.get('ref')):
        return False
    have, given = have_inventory(sc)
    return bool(given) and norm_element(p) not in have


def stranger_findings(sc):
    """CHECK F-STRANGER: each stranger with no sheet: drawn by words (no picture made), or in the pictures with none."""
    out = []
    have, given = have_inventory(sc)
    for p in sc.cast + sc.extras:
        P = sc.P(p)
        if not isinstance(p, str) or not p.startswith('@') or P.get('kind') != 'stranger' or P.get('sheet'):
            continue
        if words_stranger(sc, p):
            out.append(('people.%s' % p, 'F-STRANGER', '%s is a stranger with no picture in `elements`: drawn by words only (its '
                        'design line) and kept out of the pictures, so the attached pictures keep their order; to attach a '
                        'picture, make its character sheet and list %s in `elements`' % (p, p)))
        elif not given:
            out.append(('people.%s' % p, 'F-STRANGER', '%s is a stranger in the pictures with no `sheet`: make its character sheet '
                        'before generating, or every picture after it shifts; or list the made pictures in `elements`, and a '
                        'stranger without one is drawn by words only' % p))
    return out


def read_have(path):
    """--have FILE: a JSON list (or {"elements": [...]}), or plain text with one tag or sheet name per line (# comments)."""
    with open(path, encoding='utf-8-sig') as f:
        raw = f.read()
    try:
        d = json.loads(raw)
        if isinstance(d, dict):
            d = d.get('elements') or d.get('have') or []
        if isinstance(d, list):
            return [x for x in d if isinstance(x, str)]
    except ValueError:
        pass
    return [ln.split('#', 1)[0].strip() for ln in raw.splitlines() if ln.split('#', 1)[0].strip()]


def attach_owner(sc, tag, role):
    """The person or thing an attached picture belongs to (its key), or None."""
    if role in ('identity', 'state', 'wardrobe'):
        for p, P in sc.people.items():
            if not isinstance(P, dict):
                continue
            if p == tag or P.get('sheet') == tag:
                return p
            for grp in ('states', 'costumes'):
                for k, S in (P.get(grp) or {}).items():
                    if isinstance(S, dict) and (S.get('sheet') == tag or p + '_' + k == tag):
                        return p
    if role == 'prop':
        return next((k for k, th in sc.things.items() if isinstance(th, dict) and th.get('sheet') == tag), None)
    return None


def assets_attached(sc, attach):
    """4.0 B09 (`assets ` took every @tag and every bible `sheet` as made): one ASSET for every attached picture that
    is not in the inventory, the card included, and one for a place given in words; then the 3.5.6 ASSET lines (strangers
    without a sheet, props, hour and crowd cards). With no inventory, nothing is assumed made."""
    AA = lib()['v40_auto']['assets']
    have, given = have_inventory(sc)
    sc.have, sc.have_given = have, given
    out = []
    state = sc.spec.get('state') or {}
    costume = sc.spec.get('costume') or {}
    for tag, role, what in attach:
        owner = attach_owner(sc, tag, role)
        names = {norm_element(tag)}
        if role == 'identity' and owner:
            names.add(norm_element(owner))
        if role == 'place' and sc.place_key:
            names.add(norm_element(sc.place_key))
        if '_registry' in sc.spec:
            names = {norm_element(tag)}
        if names & have:
            continue
        P = sc.P(owner) if owner else {}
        nm = en_name(sc, owner) if owner and owner in sc.people else ''
        if role == 'identity':
            many = people_count(sc, owner)[0] if owner else 1
            key = 'animal' if sc.is_animal(owner) else ('group' if (P.get('kind') == 'group' or many > 1) else 'identity')
            out.append(fill(AA[key], name=nm or tag, tag=tag, count=num_word(many, 'en')))
        elif role == 'state':
            S = (P.get('states') or {}).get(state.get(owner)) or {}
            out.append(fill(AA['state'], name=nm or tag, tag=tag, state=canon(S.get('text')) or state.get(owner) or ''))
        elif role == 'wardrobe':
            C = (P.get('costumes') or {}).get(costume.get(owner)) or {}
            out.append(fill(AA['wardrobe'], name=nm or tag, tag=tag, costume=canon(C.get('text')) or costume.get(owner) or ''))
        elif role == 'prop':
            th = sc.things.get(owner) or {}
            out.append(fill(AA['prop'], name=T(th.get('name') or owner or tag, 'en'), tag=tag))
        elif role == 'place':
            out.append(fill(AA['place'], name=T(sc.place.get('name'), 'en') or tag, tag=tag))
        else:
            out.append(fill(AA['ref'], role=role, tag=tag))
    if sc.place and not sc.place.get('card'):
        out.append(fill(AA['words_place'], name=T(sc.place.get('name'), 'en') or sc.place_key or '-'))
    sc.assets = list(dict.fromkeys(out + list(sc.assets or [])))


def questions(sc, beats):
    spec = sc.spec
    hour = spec.get('hour')
    pstate = spec.get('place_state')
    pname = T(sc.place.get('name') or sc.place.get('card'), 'en')
    if hour and sc.place.get('hour') and hour != sc.place.get('hour'):
        sc.asks.insert(0, ('The card of %s is a %s card and this scene is at %s: is there a %s card of %s?'
                           % (pname, sc.place['hour'], hour, hour, pname),
                           'the card\'s own light, unchanged; the light comes from the card'))
        sc.assets.append(fill(lib()['assets']['hour'], place=pname, hour=hour))
    if pstate and not sc.card_note:
        sc.asks.insert(0, ('The card of %s shows it without "%s": is there a card of %s with %s?' % (pname, pstate, pname, pstate),
                           'the card as it is'))
        sc.assets.append(fill(lib()['assets']['hour'], place=pname, hour=pstate))
    has_feel = any(b.get('feel') for b in beats) or spec.get('want')
    if not has_feel and any(b.type in ('talk', 'confront', 'intimate', 'reveal') for b in beats) and sc.cast:
        a = sc.cast[0]
        bpart = sc.cast[1] if len(sc.cast) > 1 else None
        q = ('What does %s want from %s in this scene (the feeling under the lines)?' % (a, bpart)) if bpart else \
            ('What does %s feel in this scene, under the surface?' % a)
        sc.asks.append((q, 'restrained defaults by beat type'))


def pass_subject(sc):
    """the pass's subject: the first beat's person, else the first person of the cast; (tag, beat) or (None, beat)."""
    for b in sc.beats:
        if b.who and b.who in sc.people:
            return b.who, b
    p = next((x for x in sc.cast if x in sc.people), None)
    return p, (sc.beats[0] if sc.beats else None)


def pass_anchor(sc, b):
    """the named thing of the place that holds the other side of a pass: a thing at the action's own spot first
    (stage_near, F-FG), then the set-up's near thing, then the card's landmarks."""
    pl = sc.place
    sn = pl.get('stage_near') or []
    cands = list(sn) if isinstance(sn, list) else [sn]
    if b is not None and b.fg:
        cands.append(b.fg)
    cands += list(pl.get('landmarks') or [])
    for c in cands:
        t = (sc.T(c) or '').strip().rstrip('.。')
        if t:
            return t
    return fill(T(lib()['words']['open_depth'], sc.lang), place=sc.T(pl.get('name')) or sc.T(pl.get('card')) or T(lib()['v354']['pass']['place_default'], sc.lang))


def pass_tail(sc, sheeted):
    """after the verbatim brief, the one
    rule in a short placement line (the subject's face on a third, the other side held by a named thing of the place),
    then the anatomy line of every sheeted person with special anatomy (owner named, a state replaces it)."""
    lang = sc.lang
    W = lib()['v354']['pass']
    L = lib()
    out = []
    who, b = pass_subject(sc)
    if who:
        third = sc.pass_third
        held = pass_anchor(sc, b)
        # the patch: the line keeps the
        # size the brief frames ("stay on her face" is a close-up), never a small face or a wide view
        size = pass_size(sc)
        key = (size or 'none') + ('_v' if sc.vertical and (size or 'none') in ('close', 'none') else '')
        line = fill(T(W['sizes'][key], lang), who=sc.label(who),
                    face=T(W['head' if sc.is_animal(who) else 'face'], lang), third=side_word(third, lang),
                    other=side_word(opp(third), lang), held=held)
        if spec_centre(sc):
            # centred on the user's request: the face on the frame's middle line, the frame symmetrical
            line = centre_words('pass_v' if sc.vertical else 'pass', lang, who=sc.label(who),
                                face=T(W['head' if sc.is_animal(who) else 'face'], lang),
                                size=centre_words('pass_size.' + (size or 'none'), lang, who=sc.label(who),
                                                  face=T(W['head' if sc.is_animal(who) else 'face'], lang)))
            if not any(f[1] == 'CENTRED' for f in sc.fixes):
                sc.fixes.append(('pass', 'CENTRED', 'force.third: centre', centre_words('note', 'en')))
        out.append(line)
        sc.pass_held = held
        sc.pass_size = size
        if not spec_centre(sc):
            sc.fixes.append(('pass', 'F-PASS', 'no placement after the brief (it renders centred and frontal)',
                             '%s %s, toward the %s third, the %s side held by %s' % (who, size or 'at the brief\'s size', third, opp(third), held)))
    for x in sheeted:
        P = sc.P(x)
        if not P.get('anatomy') or sc.is_animal(x) or 'F-ANATOMY' in sc.keep:
            continue
        keep = [c for c, part, side in anatomy_clauses(sc, x, P.get('anatomy'))]
        if P.get('staging'):
            keep.append(owner_named(sc, x, sc.T(P['staging']).rstrip('.。')))
        txt = ('; ' if lang == 'en' else '；').join(keep)
        if txt:
            out.append(fill(T(L['format']['body'], lang), text=sc.label(x) + (' — ' if lang == 'en' else '的身体：') + txt)
                       + ('。' if lang == 'zh' else '.'))
            sc.anatomy_shots.setdefault(x, []).append(1)
    fin = pass_final(sc, who) if who else None
    if fin:
        out.append(fin)
    return '\n'.join(out)


def pass_size(sc):
    """3.5.4 patch: the subject's size from the brief's own frame words: 'close' ("stay on her face", a close-up),
    'chest', 'medium', 'full', or None when the brief gives none (or asks for a wide: the line then names no size)."""
    brief = sc.T(sc.spec.get('brief')) or ''
    S = lib()['v354']['pass']['size_rx']
    for z in ('chest', 'close', 'medium', 'full'):
        if re.search(S[z + '_en'], brief, re.I) or re.search(S[z + '_zh'], brief):
            return z
    return None


def pass_final(sc, who):
    """3.5.4 patch: the pass ends on one sentence that states the brief's
    final action (its last sentence with a step, a walk or a way out, from that clause on) and when it happens, finished
    about 2 s before the end; the time comes from the spec's beats when they give it. F-PROP and F-HELD run on it."""
    lang = sc.lang
    W = lib()['v354']['pass']
    brief = sc.T(sc.spec.get('brief')) or ''
    mv = RX['move_' + lang]
    sents = [x.strip() for x in re.split(r'(?<=[.!?。！？])\s*|\n+', brief) if x and x.strip()]
    sent = next((x for x in reversed(sents) if mv.search(x)), None)
    if not sent:
        return None
    m = mv.search(sent)
    seps = [x for x in re.finditer(W['clause_' + lang], sent) if x.end() <= m.start()]
    do = sent[seps[-1].end():] if seps else sent
    do = do.strip().rstrip('.!?。！？').strip()
    lab = sc.label(who)
    if lang == 'en':
        names = [x for x in (T(sc.P(who).get('name'), 'en'),) if x]
        head = re.match(r"(she|he|they|it|%s)\b\s*" % '|'.join(re.escape(n) for n in names) if names else r"(she|he|they|it)\b\s*", do, re.I)
        do = (lab + ' ' + do[head.end():]) if head else (do if do.startswith(lab) else lab + ' ' + do)
    else:
        head = re.match(r'(她|他|它)', do)
        do = (lab + ' ' + do[head.end():]) if head else (do if do.startswith(lab) else lab + ' ' + do)
    do = fix_text(sc, do, 'pass final action', {'third': sc.pass_third, 'centre': spec_centre(sc)},
                  codes=('F-CENTRE', 'F-HELD', 'F-NEG', 'F-THING'))
    # F-PROP clause by clause, so a prop put away beside the move never takes the move with it
    pieces = re.split('(' + W['clause_' + lang] + ')', do)
    do = ''.join(face_prop_text(sc, x, 'pass final action', 'end', who) if k % 2 == 0 else x for k, x in enumerate(pieces))
    # when: the beat that plays the move, else three seconds before the end; finished about 2 s before the end
    e = sc.dur - 2 if sc.dur >= 8 else max(1, sc.dur - 1)
    t = None
    for b in reversed(sc.beats or []):
        for tt, seg in timed_clauses(b.do_c or ''):
            if RX['move_en'].search(seg) or RX['move_zh'].search(seg):
                t = tt
        if t is not None:
            break
    if t is None or t > e - 2:
        new = max(0, e - lib()['v351']['face']['final_min'])
        if t is not None:
            sc.fixes.append(('pass final action', 'F-TIMING', 'the last action at %s s' % fmt_t(t), '%s s: it plays in full, finished by %s s' % (fmt_t(new), fmt_t(e))))
        t = new
    sc.pass_final_t = (t, e)
    return fill(T(W['final'], lang), t=fmt_t(t), do=do, e=fmt_t(e), n=fmt_t(sc.dur - e), obj=sc.pron(who, 'obj'))


def pass_own_refs(sc):
    """if1b: a hand-written prompt in pass mode with no `cast` carries its own reference list. The engine prints no
    reference rows, no place row and no design lines before it; the pictures to attach are the @tags the brief names,
    in the order it first names them."""
    return getattr(sc, 'rewrite', 'fix') == 'advise' and not sc.spec.get('cast')


def brief_refs(sc):
    bt = sc.T(sc.spec.get('brief')) or ''
    places = sc.bible.get('places') if isinstance(sc.bible.get('places'), dict) else {}
    out, seen = [], set()
    for m in re.finditer(r'@[A-Za-z0-9_]+', bt):
        tag = m.group(0)
        if tag in seen:
            continue
        seen.add(tag)
        p = next((x for x in sc.people if x == tag or sc.P(x).get('sheet') == tag), None)
        th = next(((k, t) for k, t in sc.things.items() if isinstance(t, dict) and t.get('sheet') == tag), None)
        pl = next((v for v in places.values() if isinstance(v, dict) and v.get('card') == tag), None)
        if p:
            out.append((tag, 'identity', 'the character sheet of %s' % en_name(sc, p)))
        elif th:
            out.append((tag, 'prop', 'the prop sheet of %s' % en_text(th[1].get('name'), th[0])))
        elif pl:
            out.append((tag, 'place', 'the place card of %s' % en_text(pl.get('name'), tag)))
        else:
            out.append((tag, 'picture', 'named in the brief'))
    return out


def render_pass(sc):
    """3.5.3, the 3.4 form: the reference map (one line per picture, no prop design text), the place line (the card's
    hour and weather), then the brief word for word, with only F-HELD and the risky-word rewrites. 3.5.4: then the
    placement line and the anatomy lines (pass_tail)."""
    lang = sc.lang
    W = lib()['v353']['pass']
    _, attach = refs_block(sc, sc.beats)
    own = pass_own_refs(sc)
    if own:
        attach = brief_refs(sc)      # if1b: the brief's own list, in the brief's order
    nth = W['nth']
    rows = []
    sheeted = []
    place_row = None
    state = sc.spec.get('state') or {}
    for k, (tag, role, what) in enumerate([] if own else attach):
        n = k + 1
        nw = nth[k] if k < len(nth) else '#%d' % n
        if role in ('identity', 'wardrobe', 'state'):
            p = next((x for x in sc.people if x == tag or sc.P(x).get('sheet') == tag or tag.startswith(x + '_')
                      or any((S or {}).get('sheet') == tag for S in list((sc.P(x).get('states') or {}).values()) + list((sc.P(x).get('costumes') or {}).values()) if isinstance(S, dict))), None)
            nm = sc.name(p) if p else tag
            if p and p not in sheeted:
                sheeted.append(p)
            if role == 'state' and p:
                S = (sc.P(p).get('states') or {}).get(state.get(p)) or {}
                rows.append(fill(T(W['state'], lang), tag=tag, name=nm, nth=nw, n=n, state=sc.T(S.get('text') or state.get(p) or '').rstrip('.。'),
                                 kind=T(W['kind_animal'] if sc.is_animal(p) else W['kind_person'], lang)))
            else:
                kind = W['kind_animal'] if (p and sc.is_animal(p)) else W['kind_person']
                rows.append(fill(T(W['person'], lang), tag=tag, name=nm, nth=nw, n=n, kind=T(kind, lang)))
        elif role == 'prop':
            key = next((x for x, th in sc.things.items() if th.get('sheet') == tag), None)
            nm = sc.T((sc.things.get(key) or {}).get('name') or key or tag)
            rows.append(fill(T(W['prop'], lang), tag=tag, name=nm, nth=nw, n=n))
        elif role == 'place':
            place_row = len(rows) if place_row is None else place_row
            rows.append(fill(T(W['place'], lang), tag=tag, nth=nw, n=n))
        else:
            rows.append(fill(T(lib()['refs'][role], lang), tag=tag))
    pl = sc.place
    where = sc.T(pl.get('pass_line')).rstrip('.。') if pl.get('pass_line') else ''
    if not where:
        where = sc.T(pl.get('name')) or pl.get('card') or '-'
        if pl.get('hour') in W['hour']:
            where += (' ' if lang == 'en' else '，') + T(W['hour'][pl['hour']], lang)
        if sc.weather:
            Wt = lib()['weather']
            kind = weather_kind(sc)
            dens = sc.weather.get('density') if sc.weather.get('density') in Wt['density_words'] else 'medium'
            where += ('，' if lang == 'zh' else ', ') + fill(T(W['weather'], lang), density=T(Wt['density_words'][dens], lang),
                                                          noun=T(kind['noun'], lang), verb=weather_verb_zh(sc) if lang == 'zh' else '')
    # 3.5.4 patch: every prop the brief names keeps its design
    # and tag line, as in 3.5.1, with its true size; a prop with a sheet keeps its map line above
    bt = sc.T(sc.spec.get('brief')) or ''
    R = lib()['refs']
    props = []
    for key, th in sorted(sc.things.items(), key=lambda kv: kv[0]):
        if not isinstance(th, dict) or th.get('sheet') or not th.get('design'):
            continue
        if not names_in(bt, [key] + [T(th.get(k), lg) for k in ('name', 'tag') for lg in ('en', 'zh')]):
            continue
        pv = sc.props.get(key)
        scale = (pv.get('scale') if isinstance(pv, dict) else None) or th.get('scale')
        sz = fill(T(lib()['v353']['scale']['ref'], lang), scale=sc.T(scale).rstrip('.。')) if scale else ''
        props.append(fill(T(R['design'], lang), name=sc.T(th.get('name') or key),
                          design=sc.T(th['design']).rstrip('.。') + sz + ('。' if lang == 'zh' else '.'), tag=sc.label(key)))
    if props and own:
        advice_add(sc, 'pass references', 'F-PASS', 'the brief names %d prop(s) of the bible with no sheet' % len(props),
                   'a design line for each before the brief: ' + ' / '.join(x[:40] for x in props))
    elif props:
        k0 = place_row if place_row is not None else len(rows)
        rows[k0:k0] = props
        sc.fixes.append(('pass references', 'F-PASS', 'no design line for %d prop(s) the brief names' % len(props),
                         'the design and tag line kept (without it a phone reads as a tablet)'))
    if own:
        pass                                                       # if1b: the brief says where it plays
    elif str(where or '').strip(' -—') or getattr(sc, 'rewrite', 'fix') != 'advise':
        rows.append(fill(T(W['location'], lang), where=where))     # if1: a brief with no place gets no empty "Location: -."
    brief = sc.T(sc.spec.get('brief'), 'brief')
    lines = []
    sb = pass_subject(sc)[1]
    sc.pass_third = sb.third if (sb is not None and sb.third in ('left', 'right')) else 'left'
    for ln in brief.split('\n'):
        if ln.strip():
            ln = fix_text(sc, ln, 'brief', {'third': sc.pass_third, 'centre': spec_centre(sc)}, codes=('F-CENTRE', 'F-HELD', 'F-NEG', 'F-SHINE', 'F-LITERAL', 'F-SIMILE',
                                                                     'F-EYES', 'F-GLOW', 'F-DAMAGE', 'F-BRACKET', 'F-THING', 'F-LIGHT'))
        lines.append(ln)
    brief = '\n'.join(lines).strip('\n')
    blocks = [('REFERENCES', '\n'.join(rows)), ('BRIEF', brief)]
    if not rows and getattr(sc, 'rewrite', 'fix') == 'advise':
        blocks = [('BRIEF', brief)]      # if1: nothing to list before the brief: it opens the prompt
    tail = pass_tail(sc, sheeted)
    if tail:
        blocks.append(('FRAME', tail))
    return blocks, attach


def render_face(sc):
    """One face that needs building: one push into its close-up, the feelings by word and one big carrier
    each at its second, the line at the push's end. 3.5.1: a prop stays in the hand
    for the whole shot, and the brief's last action is played in full, the frame going with it."""
    L = lib()
    M = L['modes']
    M5 = L['v351']['face']
    lang = sc.lang
    beats = sc.beats
    b = beats[0]
    who = sc.label(b.who)
    su = sc.setups.get(b.setup, {})
    thr = sc.T(su.get('glass') or su.get('opening') or '')
    through = fill(T(M['face_through'], lang), what=thr) if thr else ''
    V = {'who': who, 'pwho': who, 'third': side_word(b.third, lang), 'other': side_word(b.other, lang), 'held_by': b.held_by,
         'peyes': fill(T(L['words']['eyes_of'], lang), who=who), 'lower': sc.T(su.get('lower') or sc.place.get('lower')) or
         sc.T(sc.place.get('ground')) or T(L['words']['floor'], lang), 'near': '', 'mass': side_word(b.other, lang), 'thing': b.thing}
    pk = 'v_close' if sc.vertical else 'pin'
    pin = fill(T(L['placements'][pk], lang), **V)
    fc = any(x.centre or centre_asked(sc, x) for x in beats)
    if fc:
        # the one face centred on the user's request (one shot: every beat of it)
        for x in beats:
            x.centre = True
        pin = centre_pin(sc, pk, V)
        sc.fixes.append(('shot 1', 'CENTRED', 'force.third: centre', centre_words('note', 'en')))
    peak = max(1, min(sc.dur - 2, int(round(sc.dur * 0.6))))
    # the last action: a move (a step, a walk, a turn, a way out) is played in full and the frame goes with it
    xl = beats[-1]
    last_do_c = (xl.get('do_c') or '') + ' ' + T(xl.get('do'), 'zh')
    final_move = len(beats) > 1 and (xl.type == 'exit' or bool(RX['move_en'].search(last_do_c) or RX['move_zh'].search(last_do_c)))
    t_last = xl.event_t if xl.event_t is not None else xl.ts
    if final_move and sc.dur - t_last < M5['final_min']:
        new_t = max(0, sc.dur - M5['final_min'])
        sc.fixes.append(('beat %d' % (xl.i + 1), 'F-TIMING', 'the last action at %s s' % fmt_t(t_last),
                         '%s s: it needs %d s to play in full' % (fmt_t(new_t), M5['final_min'])))
        t_last = new_t
    if final_move:
        peak = min(peak, max(1, int(t_last) - 1))
    # the face mode keeps its 3.5.6 form, with WHERE for the single face's place
    b2w = Obj(b)
    b2w.size = 'close'
    where = where_text(sc, b2w, dict(L['angles'], **L['angles_forced']).get(b.angle) or {'class': 'face'}).rstrip('.。')
    blocks = {'HEAD': L2('format.shot', lang, n=1, a=0, b=sc.dur, s=b.setup),
              'FRAME': fill(T(M['face_frame'], lang), who=who, through=through,
                            pin=pin + (('；' if lang == 'zh' else '; ') + where if where else ''))}
    vw = L['views']['29' if not sc.glass == 'anamorphic' else 'ana40']
    blocks['VIEW'] = T(L['format']['view'], lang) + T(vw, lang) + ('。' if lang == 'zh' else '.')
    # one even push-in, no dolly track (a device the model may draw, and a rail under a handheld FORMAT)
    if final_move:
        blocks['CAMERA'] = fill(T(M['face_camera_move_402'], lang), setup=setup_text(sc, b.setup), who=who, peak=peak,
                                t=fmt_t(t_last), obj=sc.pron(b.who, 'obj'))
    else:
        blocks['CAMERA'] = fill(T(M['face_camera_402'], lang), setup=setup_text(sc, b.setup), who=who, peak=peak)
    b2 = Obj(b)
    b2.size = 'close'
    lt = light_line(sc, b2, dict(V, thing=b.thing or ''), True)
    hs = hour_sky_line(sc)
    if hs:
        lt = (lt.rstrip() + hs) if lt else 'LIGHT — ' + hs.strip()
    if lt:
        blocks['LIGHT'] = sing_limbs(sc, b.who, lt, lang)
    acts = []
    to_lens = sc.spec.get('to_lens') or any(re.search(r'\b(?:lens|camera)\b|镜头', T(x.get('do'), 'en') + T(x.get('do'), 'zh'))
                                             for x in beats)
    # the lines sit at the push's end and end about a second before the last frame
    allw = [(x, k) for x in beats for k in range(len(x.lines))]
    end_t = sc.dur - 1
    wins = {}
    for x, k in reversed(allw):
        a0, e0 = x.windows[k]
        w = e0 - a0
        wins[(x.i, k)] = (max(0, end_t - w), end_t)
        end_t = max(0, end_t - w - 1)
    for x in beats:
        x.windows = [wins.get((x.i, k), x.windows[k]) for k in range(len(x.lines))]
    for x in beats:
        wh = 'beat %d do' % (x.i + 1)
        do = fix_text(sc, sc.T(x.get('do'), wh), wh, {'third': b.third, 'toward': b.toward, 'frontal_ok': to_lens, 'centre': fc})
        do = fix_zh_chars(sc, do, wh)
        do = face_prop_text(sc, do, wh, 'do', x.who)
        x.do_final = do
        # no mood label of the beat type ("stillness over worry"); the writer's own
        # `feel` only on a beat with no task (`by`), and the beat's task printed as its acting cue
        vb = sc.av['beats'][x.i] if getattr(sc, 'av', None) and x.i < len(sc.av['beats']) else None
        has_by = bool(vb and ''.join(AC._both(vb.get('by'))))
        feel = '' if has_by else sc.T(x.get('feel'), 'beat %d feel' % (x.i + 1))
        t = x.event_t if x.event_t is not None else x.ts
        if x is xl and final_move:
            if feel:
                acts.append(fill(T(M5['moment_final'], lang), t=fmt_t(t_last), feel=feel, do=do.rstrip('.。'), e=fmt_t(sc.dur - 1))
                            + ('。' if lang == 'zh' else '.'))
            else:
                acts.append(fill(T(M['moment_final_402'], lang), t=fmt_t(t_last), do=do.rstrip('.。'), e=fmt_t(sc.dur - 1))
                            + ('。' if lang == 'zh' else '.'))
        elif feel:
            acts.append(fill(T(M['moment'], lang), t=fmt_t(t), feel=feel, do=do.rstrip('.。')) + ('。' if lang == 'zh' else '.'))
        else:
            acts.append(fill(T(M['moment_402'], lang), t=fmt_t(t), do=do.rstrip('.。')) + ('。' if lang == 'zh' else '.'))
        if vb is not None:
            acts += [sing_limbs(sc, vb.get('actor'), c, lang) for c in AC.shot_cue(vb, {x.who: 'front'} if x.who else {}, 'close', lang)]
        for (sp, line, how), (a, e), vo in zip(x.lines, x.windows, x.line_vo or [False] * len(x.lines)):
            lg = line_lang(sc, sp, line)
            if vo:
                acts.append(vo_text(sc, 'action', sp, line, how, a, e, lg if lang == 'en' else L['delivery']['languages'].get(lg, lg)))
                continue
            hw = sc.T(how) or type_how(sc, x, sp, lang)
            says = lang == 'zh' and re.search(r'说(?:$|[，、])', hw.rstrip('。，'))      # 4.0.2
            acts.append(fill(T(L['delivery']['line_how_says' if says else 'line'], lang), a=a, b=e,
                             lang=lg if lang == 'en' else L['delivery']['languages'].get(lg, lg),
                             how=hw.rstrip('。，') if says else hw, who=sc.label(sp), line=line, lb='{', rb='}'))
    if to_lens:
        acts.append(fill(T(M['lens'], lang), who=who))
    if not final_move:
        acts.append(T(M['hold_last'], lang))
    if sc.spec.get('end'):
        end = fix_text(sc, sc.T(sc.spec.get('end'), 'end'), 'end', {'third': b.third, 'toward': b.toward, 'centre': fc})
        end = fix_zh_chars(sc, end, 'end')
        end = face_prop_text(sc, end, 'end', 'end', b.who)
        acts.append(fill(T(L['format']['last'], lang), end=end.rstrip('.。')))
    an = animal_anatomy(sc, b.who) if sc.is_animal(b.who) else sc.P(b.who).get('anatomy')
    if an:
        acts.append(fill(T(L['format']['body'], lang), text=who + (' — ' if lang == 'en' else '的身体：') + sc.T(an).rstrip('.。')) + ('。' if lang == 'zh' else '.'))
    acts = [re.sub(r'^[\s。．.，,；;：:、]+', '', x) for x in acts if isinstance(x, str)]     # no lone full stop
    blocks['ACTION'] = T(L['format']['action'], lang) + ('' if lang == 'zh' else ' ').join(x for x in acts if x.strip(' 。.，,；;'))
    order = L['format']['shot_order'][lang]
    return '\n'.join(blocks[k] for k in order if blocks.get(k))


def nobody_words(sc, blocks):
    """a scene with no people near the camera: the person words of the shared templates become the place's
    (view, set-ups, the handheld law), and a LIGHT or STYLE clause about hair, faces, skin or figures is left out."""
    N = lib()['v40_auto']['nobody']
    lang = sc.lang
    out = []
    for k, txt in blocks:
        for a, b in N['swap'][lang]:
            txt = txt.replace(a, b)
        lines = []
        for ln in txt.split('\n'):
            if ln.startswith(('LIGHT —', 'STYLE —')):
                head, _, body = ln.partition(' — ')
                parts = re.split(r'(; |；|\. |。)', body)
                keep = [parts[0]]
                for j in range(1, len(parts) - 1, 2):
                    seg = parts[j + 1]
                    if re.search(N['person_rx'], seg, re.I) and not RX['tag'].search(seg):
                        continue
                    keep += [parts[j], seg]
                new = ''.join(keep).rstrip('; ；')
                if body.rstrip().endswith(('.', '。')) and not new.endswith(('.', '。')):
                    new += '。' if lang == 'zh' else '.'
                ln = head + ' — ' + new
            lines.append(ln)
        out.append((k, '\n'.join(lines)))
    return out


def render(sc):
    beats = sc.beats
    lang = sc.lang
    blocks = []
    if sc.mode == 'pass':
        blocks, attach = render_pass(sc)
        blocks = draw_pass(sc, blocks)      # 4.0.2
        if lang == 'zh':
            blocks = zh_finish(sc, [(k, zh_space(t)) for k, t in zh_chars_all(sc, blocks)])
        text = '\n\n'.join(t for k, t in blocks) + '\n'
        assert_filled(sc, text)
        return text, blocks, attach
    refs, attach = refs_block(sc, beats)
    # the shots are written first (their ends feed the SHOT LIST rows)
    shots = []
    if sc.mode == 'face':
        shots.append(('SHOT 1', self_audit(sc, beats[0], render_face(sc))))
    else:
        for b in beats:
            txt = render_shot(sc, b)
            txt = self_audit(sc, b, txt)
            shots.append(('SHOT %d' % (b.i + 1), txt))
    locks = locks_block(sc, beats)
    if sc.mode == 'face':
        # face mode keeps its 3.5.6 form (it won), with the 4.0 fixes
        blocks.append(('REFERENCES', refs))
        blocks.append(('GOAL', goal_block(sc, beats)))
        blocks.append(('FORMAT', format_block(sc, beats)))
        blocks.append(('SOUND1', music_policy(sc, beats, T(lib()['audio']['start'], lang), lang)))
        if not sc.nobody:
            cb = cast_block(sc, beats)
            if cb:
                blocks.append(('CAST', cb))
        blocks.append(('PLACE', place_block(sc, beats)))
        if sc.blk:
            blocks.append(('WHERE EVERYONE IS', sc.blk.head_block(list(dict.fromkeys(b.setup for b in beats if b.setup)))))
        blocks.append(('PHYSICS', physics_block(sc, beats)))
        wb = weather_block(sc)
        if wb:
            blocks.append(('WEATHER', wb))
        blocks.extend(shots)
        blocks.append(('SOUND', sound_block(sc, beats)))
        blocks.append(('STYLE', twin_rewrite(sc, style_block(sc), 0.0, float(sc.dur))))
        blocks.append(('LOCKS', locks))
    else:
        blocks = scene_blocks(sc, beats, refs, shots, locks, compact=False)
    if sc.nobody:
        blocks = nobody_words(sc, blocks)
    blocks = bare_keys(sc, blocks)
    # binding of tags
    if sc.binding in ('names', 'images'):
        order = [a[0] for a in attach]
        names = {}
        for p in sc.people:
            if p.startswith('@'):
                sheet = sc.P(p).get('sheet') or p
                names[p] = ('@Image%d' % (order.index(sheet) + 1)) if (sc.binding == 'images' and sheet in order) else sc.name(p)
        sc._bind_names = names
        nb = []
        for k, txt in blocks:
            if k == 'REFERENCES' and sc.binding == 'names':
                nb.append((k, txt))
                continue
            for tg in sorted(names, key=len, reverse=True):
                txt = re.sub(re.escape(tg) + r"(?![A-Za-z0-9_])\s?('s\b)?", lambda m, v=names[tg]: v + ("'s" if m.group(1) else ' '), txt)
            nb.append((k, re.sub(r' +([,.;:])', r'\1', txt)))
        blocks = nb
    blocks = draw_pass(sc, blocks)      # no device, crew or production noun in any block
    if lang == 'zh':
        blocks = zh_finish(sc, [(k, zh_space(t)) for k, t in zh_chars_all(sc, blocks)])
    else:
        # a tag keeps its space before 's (it binds); plain words take the apostrophe
        blocks = [(k, re.sub(r"(\S+) 's\b", lambda m: m.group(0) if m.group(1).startswith('@') else m.group(1) + "'s", t))
                  for k, t in blocks]
        blocks = [(k, re.sub(r"(\S+) ([,;])", lambda m: m.group(0) if m.group(1).startswith('@') else m.group(1) + m.group(2), t))
                  for k, t in blocks]
        blocks = [(k, grammar_en(t)) for k, t in blocks]     # no "'s the", "the a" left by a template
    if sc.mode == 'scene':
        blocks = head_audit(sc, blocks)
    text = '\n\n'.join(t for k, t in blocks) + '\n'
    assert_filled(sc, text)
    return text, blocks, attach


def finish_blocks(sc, blocks):
    """The text passes that run on every block after the layout (tag binding, Chinese spacing and swaps, English
    grammar), for blocks written after the first pass (the compact SHOT LIST)."""
    lang = sc.lang
    if sc.nobody:
        blocks = nobody_words(sc, blocks)
    blocks = bare_keys(sc, blocks)
    blocks = stranger_tags(sc, blocks)
    if sc.binding in ('names', 'images'):
        names = getattr(sc, '_bind_names', None) or {}
        nb = []
        for k, txt in blocks:
            for tg in sorted(names, key=len, reverse=True):
                txt = re.sub(re.escape(tg) + r"(?![A-Za-z0-9_])\s?('s\b)?", lambda m, v=names[tg]: v + ("'s" if m.group(1) else ' '), txt)
            nb.append((k, re.sub(r' +([,.;:])', r'\1', txt)))
        blocks = nb
    blocks = draw_pass(sc, blocks)      # 4.0.2
    if lang == 'zh':
        return zh_finish(sc, [(k, zh_space(t)) for k, t in zh_chars_all(sc, blocks)])
    blocks = [(k, re.sub(r"(\S+) 's\b", lambda m: m.group(0) if m.group(1).startswith('@') else m.group(1) + "'s", t))
              for k, t in blocks]
    blocks = [(k, re.sub(r"(\S+) ([,;])", lambda m: m.group(0) if m.group(1).startswith('@') else m.group(1) + m.group(2), t))
              for k, t in blocks]
    return [(k, grammar_en(t)) for k, t in blocks]


def stranger_tags(sc, blocks):
    """2.2.0: the @tag of a stranger drawn by words only (words_stranger) is written as their words in every block
    ("@courier's hands" -> "the courier's hands"; a sentence that opens on it is capitalised)."""
    tags = sorted((p for p in sc.people if words_stranger(sc, p)), key=len, reverse=True)
    if not tags:
        return blocks
    out = []
    for k, t in blocks:
        for tg in tags:
            lab = sc.label(tg)
            t = re.sub(r'(^|[.!?。！？]\s+|\n)' + re.escape(tg) + r'(?![A-Za-z0-9_])',
                       lambda m: m.group(1) + (lab[:1].upper() + lab[1:] if sc.lang == 'en' else lab), t)
            t = re.sub(re.escape(tg) + r'(?![A-Za-z0-9_])', lab, t)
        out.append((k, t))
    return out


def bare_keys(sc, blocks):
    """a person written by a bare bible key (the_line, the_cow, the_concierge) in any
    block (the blocking and acting texts name people by key) is written by its label instead: the sheet REFERENCES binds,
    else its bible tag words."""
    keys = sorted((p for p in sc.people if isinstance(p, str) and not p.startswith('@') and p not in sc.things
                   and re.fullmatch(r'[a-z0-9]+(?:_[a-z0-9]+)+', p)), key=len, reverse=True)      # never a plain word ("boy")
    if not keys:
        return blocks
    rx = re.compile(r'(?<![A-Za-z0-9_@])(' + '|'.join('(?:' + re.escape(k) + '|' + re.escape(k[:1].upper() + k[1:]) + ')'
                                                     for k in keys) + r')(?![A-Za-z0-9_])')
    low = {k.lower(): k for k in keys}

    def rep(m):
        w = m.group(1)
        lab = sc.label(low[w.lower()])
        if w[:1].isupper() and lab[:1].isalpha():
            lab = lab[:1].upper() + lab[1:]
        return lab
    return [(k, rx.sub(rep, t)) for k, t in blocks]


HEAD_MAX = 2000
HEAD_BOUNDARY = 3600    # — safe up to 2,000 est. tokens, a boundary up to about 3,600, 0.3 past it


def head_audit(sc, blocks):
    """: the head (everything before the first shot) is at most 2,000 est. tokens; above that the SHOT LIST
    rows are written in compact label form, never cut. Records head_tokens and where the last row ends."""
    def head_of(bl):
        out = []
        for k, t in bl:
            if re.match(r'SHOT \d+$', k):
                break
            out.append(t)
        return '\n\n'.join(out)
    ht = est_tokens(head_of(blocks))
    compact = False
    if ht > HEAD_MAX and sc.layout == 'A' and any(k == 'SHOT LIST' for k, _ in blocks):
        rows = finish_blocks(sc, [('SHOT LIST', shot_list_block(sc, sc.beats, compact=True))])[0]
        blocks = [rows if k == 'SHOT LIST' else (k, t) for k, t in blocks]
        compact = True
        ht2 = est_tokens(head_of(blocks))
        # nothing in the spec needs fixing, so this is a NOTE with the size of every
        # head block (where the tokens go); a CHECK only past 's boundary of about 3,600 tokens, where items were
        # followed 0.3 of the time. Nothing is cut; compact rows are the one format step.
        sizes = []
        for k, t in blocks:
            if re.match(r'SHOT \d+$', k):
                break
            sizes.append('%s %d' % (k, int(round(est_tokens(t)))))
        msg = ('the head is about %d est. tokens (over %d): the SHOT LIST rows are written in compact label form (%d est. '
               'tokens now); nothing is cut; head blocks: %s' % (ht, HEAD_MAX, ht2, ', '.join(sizes)))
        if ht2 > HEAD_BOUNDARY:
            sc.checks.append(('HEAD', 'L33', msg + '; past about %d tokens the model follows little: split the clip into two '
                                                   'generations (continues)' % HEAD_BOUNDARY))
        else:
            sc.tips.append('L33 ' + msg)
        ht = ht2
    text = '\n\n'.join(t for k, t in blocks)
    last = None
    if sc.layout == 'A':
        for k, t in blocks:
            if k == 'SHOT LIST':
                i = text.find(t)
                last = i + len(t) if i >= 0 else None
    else:
        sh = [t for k, t in blocks if re.match(r'SHOT \d+$', k)]
        if sh:
            i = text.find(sh[-1])
            last = i + len(sh[-1].split('\n')[0]) if i >= 0 else None
    sc.head_info = {'layout': sc.layout, 'head_tokens': int(round(ht)), 'compact_rows': compact,
                    'last_row_end': last, 'last_row_tokens': int(round(est_tokens(text[:last]))) if last is not None else None}
    return blocks


def shot_list_block(sc, beats, compact=False):
    W4 = lib()['v40_int']
    return '\n'.join([T(W4['list_title'], sc.lang)] + [shot_row(sc, b, compact) for b in beats])


def scene_blocks(sc, beats, refs, shots, locks, compact=False):
    """, layout A (with the SHOT LIST) or B (the same label row as the first line of each shot):
    HEAD = TASK, REFERENCES, WHO PLAYS WHAT, LINES, WHERE EVERYONE IS,
    [SHOT LIST], FORMAT (+ the audio policy); BODY = the shots; TAIL = PLACE (+ LIGHT), WEATHER, PHYSICS, [CAST],
    REFERENCE DETAIL, SOUND, STYLE, LOCKS."""
    lang = sc.lang
    W4 = lib()['v40_int']
    lk = locks.split('\n')
    count_line = lk[1] if len(lk) > 1 and not lk[1].startswith(('@', 'LOCK')) else ''
    blocks = [('TASK', task_block(sc, beats, goal_block(sc, beats), count_line)), ('REFERENCES', refs)]
    # WHO PLAYS WHAT stays in the head in both languages: it holds each person's one timed tell, and a tell that
    # lives only in a shot's ACTION, past the reading window, is dropped (blind language A/B: the English build
    # with it after the shots lost 7 of 8 scenes to the Chinese build that keeps it in the head)
    wpw_tail = False
    wpw_block = None
    cb = '' if sc.nobody else cast_block(sc, beats)
    if getattr(sc, 'av', None) and not sc.nobody:
        wpw = AC.who_plays_what(sc.av, lang)
        body = T(W4['who_title'], lang) + '\n' + AC.house_line(lang) + ('\n' + wpw if wpw else '')
        if cb and sc.layout == 'A':
            body += '\n' + '\n'.join(cb.split('\n')[1:])      # layout A: CAST merges into WHO PLAYS WHAT
            cb = ''
        wpw_block = ('WHO PLAYS WHAT', body)
        if not wpw_tail:
            blocks.append(wpw_block)
        ll_ = WR.lang_line(sc, beats) if sc.av['lines'] else ''      # 2.3.0: the one language line
        if sc.av['lines'] and R6.speech():
            blocks.append(('LINES', (ll_ + '\n' if ll_ else '') + R6.lines_block(sc, lang)))     # one register line, each line once
        elif sc.av['lines']:
            blocks.append(('LINES', (ll_ + '\n' if ll_ else '') + T(W4['lines_title'], lang) + '\n' + AC.lines_ledger(sc.av, lang)))
    if sc.blk:
        blocks.append(('WHERE EVERYONE IS', sc.blk.head_block(list(dict.fromkeys(b.setup for b in beats if b.setup)))))
    if sc.layout == 'A':
        blocks.append(('SHOT LIST', shot_list_block(sc, beats, compact)))
    blocks.append(('FORMAT', format_block(sc, beats)))
    blocks.append(('SOUND1', music_policy(sc, beats, T(lib()['audio']['start'], lang), lang)))
    if sc.layout == 'B':
        shots = [(k, shot_row(sc, beats[int(k.split()[1]) - 1]) + '\n' + t.split('\n', 1)[1] if '\n' in t else t)
                 for k, t in shots]
    blocks.extend(shots)
    if wpw_tail and wpw_block:
        blocks.append(wpw_block)
    blocks.append(('PLACE', place_block(sc, beats)))
    wb = weather_block(sc)
    if wb:
        blocks.append(('WEATHER', wb))
    blocks.append(('PHYSICS', physics_block(sc, beats)))
    if cb:
        blocks.append(('CAST', cb))
    rd = ref_detail_block(sc)
    if rd:
        blocks.append(('REFERENCE DETAIL', rd))
    blocks.append(('SOUND', sound_block(sc, beats)))
    blocks.append(('STYLE', twin_rewrite(sc, style_block(sc), 0.0, float(sc.dur))))
    blocks.append(('LOCKS', locks))
    return blocks


class TemplateError(Exception):
    """An unfilled {placeholder} left in a built prompt: a template bug, a hard build error."""


def assert_filled(sc, text):
    """no {name} placeholder outside the spoken lines and the writer's own text."""
    probe = text
    for b in sc.beats or []:
        for ln in b.lines or []:
            probe = probe.replace('{%s}' % ln[1], '')
    left = set(re.findall(r'\{[a-z_]+\}', probe))
    if left:
        raw = json.dumps(sc.spec, ensure_ascii=False) + json.dumps(sc.bible, ensure_ascii=False)
        left = sorted(m for m in left if m not in raw)
    if left:
        raise TemplateError('unfilled template placeholder%s %s in the prompt of %s' % ('s' if len(left) > 1 else '', ', '.join(left), sc.file_id))


RAW_KEY = re.compile(r'(?<![@A-Za-z0-9_])([a-z][a-z0-9]*_[a-z0-9_]+)(?![A-Za-z0-9_])')


def zh_finish(sc, blocks):
    """the last pass over a Chinese prompt. (1) a raw bible key (the_cow, the_corrigans) is printed as the
    thing's Chinese label; (2) the safe repairs of template fills (zhgrammar 'fix' rules: 个人个人, 在坐在, 光的光,
    ，；, 柔和的柔和的, 5 秒 …), each recorded (F-ZH-GRAMMAR, and a fix-level lint finding ZLnn); the spoken lines, the
    quotes and the @tags are never touched; (3) a field with no Chinese name or default is an F-LANG check naming it."""
    if getattr(sc, 'zh_repairs', None) is None:
        sc.zh_repairs = []
    keys = {k: sc.label(k) for k in sc.people if isinstance(k, str) and not k.startswith('@') and RAW_KEY.fullmatch(k)}
    keys.update({k: sc.label(k) for k in list(sc.things) + list(sc.props)
                 if isinstance(k, str) and RAW_KEY.fullmatch(k) and RX['han'].search(sc.label(k) or '')})
    lab_blocks = []
    for k, t in blocks:
        if keys and RAW_KEY.search(t):
            spans = ZG.protected_spans(t)

            def lab(m):
                if any(a <= m.start() < b for a, b in spans) or m.group(1) not in keys:
                    return m.group(0)
                v = keys[m.group(1)]
                return v if RX['han'].search(v or '') else m.group(0)
            t2 = RAW_KEY.sub(lab, t)
            if t2 != t:
                sc.fixes.append((k, 'F-ZH-KEY', 'a raw bible key', 'its Chinese label'))
                t = zh_space(t2)
        lab_blocks.append((k, t))
    todo = ZG.faults('\n\n'.join(t for _, t in lab_blocks))      # the repairs this prompt needs, if any (one pass)
    out = []
    for k, t in lab_blocks:
        if k == 'BRIEF' and brief_as_written(sc):
            out.append((k, t))      # if1c: "10 秒" in the user's text stays "10 秒"
            continue
        t2, done = ZG.repair(t, ids=todo) if todo else (t, [])
        if done:
            for rid, a, b in done:
                sc.zh_repairs.append((k, rid, a, b))
            sc.fixes.append((k, 'F-ZH-GRAMMAR', ', '.join(sorted({d[0] for d in done})), '%d template fills repaired' % len(done)))
            t = t2
        out.append((k, t))
    for fld, en in getattr(sc, 'zh_missing', None) or []:
        c = (fld, 'F-LANG', 'no Chinese for "%s" in %s: give the field as {"en": ..., "zh": ...}; the English is printed as written'
             % (en, fld))
        if c not in sc.checks:
            sc.checks.append(c)
    return out


def zh_hook(sc):
    """the ZH grammar lint as findings of the lint loop. The repairs zh_finish applied are fix-level findings
    (one per rule, with its count and an example); a rule that still fires is an error when the words are the engine's,
    a CHECK when they stand in the spec or bible as written (DECISIONS #19: the writer's own words never block)."""
    raw = json.dumps(sc.spec, ensure_ascii=False) + json.dumps(sc.bible, ensure_ascii=False)

    def hook(text, blocks, R, lang):
        if lang != 'zh':
            return []
        out = []
        by = {}
        for k, rid, a, b in getattr(sc, 'zh_repairs', None) or []:
            by.setdefault(rid, []).append((k, a, b))
        for rid, rows in sorted(by.items()):
            out.append({'code': rid, 'severity': 'fix', 'shot': None,
                        'msg': '%s: %d template fill%s repaired (e.g. %s: "%s" -> "%s")' % (
                            ZG_WHAT.get(rid, rid), len(rows), '' if len(rows) == 1 else 's', rows[0][0], rows[0][1].strip(), rows[0][2].strip()),
                        'hint': {'zh_fix': rid, 'rule': rid, 'applied': len(rows)}})
        seen = set()
        # English and raw keys inside Chinese (ZL06, ZL07): lint40 L03 / F-LANG report them with the field. Each block is
        # linted once per text (a re-solve pass re-lints only the shots it changed); the rules that read the whole prompt
        # (ZL28 day words at night, ZL29) run on the whole text
        whole, local = ZG_HOOK_RULES()
        found = []
        for name, btxt in (blocks or [('', text)]):
            if btxt not in _ZH_LINT_CACHE:
                _ZH_LINT_CACHE[btxt] = ZG.lint(btxt, only=local)
            m_ = re.match(r'SHOT (\d+)$', name or '')
            found += [(h, btxt, int(m_.group(1)) if m_ else None) for h in _ZH_LINT_CACHE[btxt]]
        found += [(h, text, _shot_at(text, h[2])) for h in ZG.lint(text, only=whole)]
        for (rid, sev, a, b, snip), src, shot in found:
            seg = src[a:b]
            writer = _writer_words(raw, src, a, b)
            sv = 'check' if (writer or sev == 'check') else 'error'
            if sv == 'check' and (rid, seg) in seen:
                continue        # advice once per rule and words, not once per shot
            seen.add((rid, seg))
            out.append({'code': rid, 'severity': sv, 'shot': shot,
                        'msg': '%s: "%s"%s' % (ZG_WHAT.get(rid, rid), snip.strip(),
                                               ' (written in the spec or bible: rewrite that field)' if writer else ''),
                        'hint': {'rule': rid, 'at': a, 'field': 'spec/bible text' if writer else None,
                                 'engine_bug': None if writer else 'zh grammar %s' % rid}})
        return out
    hook.__name__ = 'zh_hook'
    return hook


class _ZGWhat(dict):
    """The rule descriptions of zhgrammar, read on first use (an English build never compiles the Chinese rules)."""
    def get(self, k, d=None):
        if not self:
            # a build message quotes the build's own words, never the rule's sample text (ZL34 quoted a
            # sample from another project in every Chinese build): a bracketed sample with Chinese in it is dropped
            self.update({r['id']: re.sub(r'\s*\((?=[^)]*[\u4e00-\u9fff])[^)]*\)', '', r['what']).strip()
                         for r in ZG.rules()})
        return dict.get(self, k, d)


ZG_WHAT = _ZGWhat()


_ZH_LINT_CACHE = {}


def ZG_HOOK_RULES():
    """(the rules that read the whole prompt, the rules linted block by block), without ZL06/ZL07."""
    rs = [r for r in ZG.rules() if r['id'] not in ('ZL06', 'ZL07')]
    return {r['id'] for r in rs if r.get('ctx')}, {r['id'] for r in rs if not r.get('ctx')}


def _writer_words(raw, text, a, b):
    """True when the words of a hit stand in the spec or bible as written: the hit itself (3 characters or more) or any
    window of 3 to 6 characters around it inside one clause."""
    seg = text[a:b]
    if len(seg) >= 3 and seg in raw:
        return True
    core = seg.strip('：，。；、 ')
    if len(core) >= 3 and core.lower() in raw.lower():
        return True         # the writer's own words with the template's punctuation around them (照片：in her hand，)
    for n in range(max(3, b - a + 1), 7):
        for i in range(max(0, b - n), a + 1):
            w = text[i:i + n]
            if len(w) == n and not re.search(r'[，。；：\n、]', w) and w in raw:
                return True
    return False


def _shot_at(text, a):
    m = None
    for m in re.finditer(r'(?m)^SHOT (\d+) \(', text[:a]):
        pass
    return int(m.group(1)) if m else None


def zh_space(t):
    t = re.sub(r'(?<=[^\s\(\[（“"{@])(@[A-Za-z0-9_]+)', r' \1', t)
    t = re.sub(r'(@[A-Za-z0-9_]+)(?=[^\sA-Za-z0-9_\)\]）”"}])', r'\1 ', t)
    return t


# ---------------------------------------------------------------- 4.0.2: the drawable-noun pass

_HEAD_HOLD = re.compile(r'(?m)^(?:SHOT \d+ \([^)\n]*\)[^\n—]*|SHOT LIST|SOUND1|[A-Z][A-Z\-]+(?: [A-Z][A-Z\-]+)*)(?= —|——|（| \(|$)')
_DEVICE_WORDS = ('camera', 'cameras', 'lens', 'lenses', 'tripod', 'monitor', 'microphone', 'crane', 'dolly', 'track', 'rail',
                 'rails', '相机', '摄像机', '摄影机', '三脚架', '话筒', '麦克风', '镜头', '监视器', '轨道')


def diegetic_words(sc):
    """The device words that name a real thing of this scene (a pawn shop's cameras, a drill on its tripod, a playing
    card): F-DRAW leaves a phrase with one of them as written."""
    got = getattr(sc, '_diegetic', None)
    if got is not None:
        return got
    texts = []

    def take(x):
        if isinstance(x, str):
            texts.append(x.lower())
        elif isinstance(x, dict):
            for k, v in x.items():
                if k not in ('status', 'evidence'):
                    take(v)
        elif isinstance(x, list):
            for v in x:
                take(v)
    take(sc.things)
    for pv in sc.props.values():
        if isinstance(pv, dict):
            for k in ('name', 'tag', 'design', 'what'):
                take(pv.get(k))       # a prop's names, never its free state text
    for t, P in sc.people.items():
        if isinstance(P, dict):
            for k in ('ref', 'costume', 'anchor', 'design', 'anatomy', 'costumes'):
                take(P.get(k))
    plan = sc.place.get('plan') if isinstance(sc.place.get('plan'), dict) else {}
    take(plan.get('marks'))
    take(plan.get('spots'))
    take(((sc.place.get('light') or {}).get('key') or {}).get('what') if isinstance(sc.place.get('light'), dict) else None)
    blob = ' '.join(texts)
    sc._diegetic = {w for w in _DEVICE_WORDS if (re.search(r'\b%s\b' % w, blob) if w.isascii() else w in blob)}
    return sc._diegetic


_DRAW_TRIG = ('lens', 'camera', 'card', 'operator', 'dolly', 'track', 'rail', 'glass', '35', 'viewer', 'handheld', 'drone', '无人机', '航拍',
              '场景卡', '卡片', '肩上', '轨道', '镜头', '摄影', '摄像', '机位', '变形', '35毫米')


class LazyRow(object):
    """a fixer row compiled on first use, with the literal triggers of which one must stand in a text (lower
    case) for the row to run; no trigger means it always runs. A build compiles only the rows its text can match."""
    __slots__ = ('pat', 'rep', 'flags', 'trig', 'code', '_rx', 'trig2')

    def __init__(self, pat, rep, flags, trig, code=None, trig2=()):
        self.pat, self.rep, self.flags, self.trig, self.code, self._rx = pat, rep, flags, trig, code, None
        self.trig2 = trig2      # a second set of triggers, one of which must stand in the text too

    @property
    def rx(self):
        if self._rx is None:
            self._rx = re.compile(self.pat, self.flags)
        return self._rx

    def wanted(self, low):
        return (not self.trig or any(t in low for t in self.trig)) and (not self.trig2 or any(t in low for t in self.trig2))


def pick_rows(rows, low):
    """The rows of a list whose triggers stand in `low`, in order (each trigger looked up once per text)."""
    key = id(rows)
    trigs = RX.get(('trigs', key))
    if trigs is None:
        trigs = RX[('trigs', key)] = tuple({t for r in rows for t in tuple(r.trig) + tuple(r.trig2)})
    present = {t for t in trigs if t in low}
    return [r for r in rows if (not r.trig or not present.isdisjoint(r.trig)) and (not r.trig2 or not present.isdisjoint(r.trig2))]


def _split_top(pat):
    """The top-level alternatives of a pattern (a '|' outside every group and class)."""
    out, depth, cls, cur, i = [], 0, False, '', 0
    while i < len(pat):
        ch = pat[i]
        if ch == '\\' and i + 1 < len(pat):
            cur += pat[i:i + 2]
            i += 2
            continue
        if cls:
            cls = ch != ']'
        elif ch == '[':
            cls = True
        elif ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        elif ch == '|' and depth == 0:
            out.append(cur)
            cur = ''
            i += 1
            continue
        cur += ch
        i += 1
    out.append(cur)
    return out


def _literal(pat):
    """The cheap triggers of a row (lower case): for each top-level alternative, its longest literal run once character
    classes, quantifiers and groups with alternatives are left out. One alternative with no literal of two characters or
    more means no trigger (the row always runs)."""
    out = []
    for br in _split_top(pat):
        br = re.sub(r'\\[bBdDsSwW]', '\x00', br)
        br = re.sub(r'\[(?:\\.|[^\]])*\]', '\x00', br)
        br = re.sub(r'\{\d+(?:,\d*)?\}|\(\?#[^)]*\)|\(\?[=!<][^)]*\)', '\x00', br)
        prev = None
        while prev != br:
            # innermost group first: alternatives or an optional group give no literal; a plain group keeps its words
            prev, br = br, re.sub(r'\((?:\?:|\?P<\w+>)?([^()]*)\)([?*]?)',
                                  lambda m: '\x00' if ('|' in m.group(1) or m.group(2)) else m.group(1), br)
        br = re.sub(r'([+*?])\?', r'\1', br)                       # a lazy quantifier is still its quantifier
        br = re.sub(r'(\\.|[^\\\x00])[?*]', '\x00', br)              # an optional character is no literal
        bits = re.split(r'\x00|\(\?:|\(\?P<\w+>|[\\\[\]\(\)\?\*\+\{\}\|\^\$\.]', br)
        best = max(bits, key=len).strip().lower() if bits else ''
        if len(best) < 2:
            return ()
        out.append(best)
    return tuple(dict.fromkeys(out))


def _draw_rows():
    """The F-DRAW and F-POS rows of both languages, each with the cheap literal triggers that must stand in a text for
    it to run (F-DRAW: its device words; F-POS: the longest literal run of the clause)."""
    got = RX.get('draw_rows')
    if got is None:
        got = []
        F = lib()['fixes']
        for lang in ('en', 'zh'):
            fl = re.I if lang == 'en' else 0
            for p, rep in (F.get('F-DRAW') or {}).get(lang) or []:
                got.append(LazyRow(p, rep, fl, tuple(t for t in _DRAW_TRIG if t in p.lower()), 'F-DRAW', _literal(p)))
            for p, rep in (F.get('F-POS') or {}).get(lang) or []:
                got.append(LazyRow(p, rep, fl, _literal(p), 'F-POS'))
        RX['draw_rows'] = got
    return got


def draw_text(sc, text, where=None):
    """F-DRAW: a device, crew or production noun in any block becomes the motion or the
    visible result ("close to the lens" -> "in the near foreground", 镜头在… -> 视点在…, "the card's viewpoint" -> "the
    near end of the place"). The spoken lines, quotes, @tags and the block headers stay. A rewrite of the writer's own
    words (the phrase stands in the spec or the bible) is a NOTE."""
    if not text or ('F-DRAW' in sc.keep and 'F-POS' in sc.keep):
        return text
    dieg = diegetic_words(sc)
    raw = getattr(sc, '_raw_blob', None)
    if raw is None:
        raw = sc._raw_blob = (json.dumps(sc.spec, ensure_ascii=False) + json.dumps(sc.bible, ensure_ascii=False)).lower()
    # the lint loop renders the same blocks again: a block already rewritten in this process is taken from the cache,
    # its writer-text NOTEs recorded again for this scene
    key = (text, frozenset(dieg), frozenset(k for k in sc.keep if k in ('F-DRAW', 'F-POS')))
    hit = _DRAW_CACHE.get(key)
    if hit is None:
        hit = _DRAW_CACHE[key] = _draw_text(sc, text, dieg)
    out, done = hit
    if where:
        for code, ph, new in done:
            if ph.lower().strip() and ph.lower() in raw:
                sc.fixes.append((where, code, ph, new))
    return out


_DRAW_CACHE = {}


def _draw_text(sc, text, dieg, only=None):
    """draw_text's rewrite: (the new text, [(code, phrase, replacement)]). `only`: a test a row must pass to run."""
    done = []
    low_all = _HEAD_HOLD.sub(' ', text).lower()        # a header ("CAMERA —") triggers no row
    rows = [r for r in pick_rows(_draw_rows(), low_all) if r.code not in sc.keep and (only is None or only(r))]
    if not rows:
        return text, done
    store = []

    def tok(s):
        store.append(s)
        return '\x02%d\x03' % (len(store) - 1)

    held = _HEAD_HOLD.sub(lambda m: tok(m.group(0)), text)
    held = RX['zh_keep'].sub(lambda m: tok(m.group(0)), held)
    for row in rows:
        rx, rep, code = row.rx, row.rep, row.code

        def one(m, rep=rep, code=code, rx=rx):
            ph = m.group(0)
            low = ph.lower()
            if rx.pattern.startswith('(?#diegetic)') and any(w in low for w in dieg):
                return ph       # the generic fallback rows only: a camera phrase ("close to the lens") is never a prop
            new = m.expand(rep)
            done.append((code, ph, new))
            return tok(new)
        held = rx.sub(one, held)
    while '\x02' in held:
        held = re.sub('\x02(\\d+)\x03', lambda m: store[int(m.group(1))], held)
    return held, done


def draw_pass(sc, blocks):
    """F-DRAW and F-POS on every block of the prompt."""
    if 'F-DRAW' in sc.keep and 'F-POS' in sc.keep:
        return blocks
    out = []
    for k, t in blocks:
        if k == 'BRIEF' and brief_as_written(sc):
            # if1d: the brief is the user's text. A camera noun in it is written as what the frame shows (机位 → 视点,
            # 摄影机 → 画面, "toward the lens" → "toward the frame"): the same thing said the way the engine's own lines
            # say it, counted in the report line CAMERA WORDS (`keep: ["F-DRAW"]` leaves them). Every other rewrite the
            # engine would make (a card, a track, the glass, a drone, F-POS) stays ADVICE.
            dieg = diegetic_words(sc)
            t2, done = _draw_text(sc, t, dieg, only=cam_word_row)
            sc.cam_words = [(ph, new) for _, ph, new in done if ph != new]
            for code, ph, new in _draw_text(sc, t2, dieg, only=lambda r: not cam_word_row(r))[1]:
                if ph != new:
                    advice_add(sc, 'brief', code, ph, new)
            out.append((k, t2))
        else:
            out.append((k, draw_text(sc, t, k)))
    return out


def brief_as_written(sc):
    """if1c, if1d: in pass mode under `rewrite: advise` the brief goes out as written (an @tag still gets its
    space): only a camera noun becomes the view word (cam_word_row); no other F-DRAW / F-POS rewrite and no
    template-fill repair on it."""
    return sc.mode == 'pass' and getattr(sc, 'rewrite', 'fix') == 'advise'


_CAM_WORD = re.compile(r'镜头|摄影机|摄像机|机位|lens|camera', re.I)
_CAM_WORD_NOT = re.compile(r'变形|球面|老镜头|每个镜头|无人机|航拍|卡|drone|operator|card|glass', re.I)


def cam_word_row(row):
    """if1d: an F-DRAW row that only renames the camera (镜头在…, 机位, 摄影机, "near the lens") as the view, the
    frame or the foreground. The rows on a location card, a dolly track, the glass or a drone say more than that."""
    return row.code == 'F-DRAW' and bool(_CAM_WORD.search(row.pat)) and not _CAM_WORD_NOT.search(row.pat)


_SHOT_HEAD = re.compile(r'(?m)^[ \t]*(?:镜头|SHOT|Shot|shot)[ \t]*(\d+)[ \t]*[（(][ \t]*(\d+(?:\.\d+)?)[ \t]*(?:秒|s)?[ \t]*'
                        r'[–—\-~至到][ \t]*(\d+(?:\.\d+)?)[ \t]*(?:秒|s)')


def brief_shots(sc):
    """if1c: the shots a hand-written brief declares ("镜头2（5–10秒）", "Shot 2 (5-10 s)"): [(start, end)], in order.
    The settings of a pass build count them, so a two-shot brief is not reported as one shot with no cut."""
    return [(a, b) for a, b, _ in brief_shot_texts(sc)]


def brief_shot_texts(sc):
    """1.2.5: [(start, end, the shot's paragraph)] for the shot heads of a hand-written brief, in order."""
    brief = sc.T(sc.spec.get('brief')) or ''
    ms, out = [], []
    for m in _SHOT_HEAD.finditer(brief):
        a, b = float(m.group(2)), float(m.group(3))
        if b > a and (not ms or a >= ms[-1][0]):
            ms.append((a, b, m))
    for i, (a, b, m) in enumerate(ms):
        end = ms[i + 1][2].start() if i + 1 < len(ms) else len(brief)
        out.append((a, b, brief[m.start():end].split('\n\n')[0].strip()))
    return out


def self_audit(sc, b, txt):
    """The one rule, checked on the script's own output: no centre words, no camera as a thing."""
    lang = sc.lang
    probe = RX['dialogue'].sub('', txt)
    probe = probe.replace('CAMERA —', '')
    hit = None if b.centre else (RX['audit_' + lang].search(probe) or RX['audit_en'].search(probe))     # centred on request
    cam = RX['cam_' + lang].search(probe) if lang == 'zh' else RX['cam_en'].search(probe)
    if hit or cam:
        # the block headers (CAMERA —, FRAME — …) are held out of the rewrite (F-THING turned "CAMERA" into
        # "frame" when another word of the shot tripped the audit)
        heads = {}

        def hold(m):
            heads['\x05%d\x06' % len(heads)] = m.group(0)
            return '\x05%d\x06' % (len(heads) - 1)
        held = re.sub(r'(?m)^(?:CAMERA|FRAME|VIEW|ACTION|LIGHT|WEATHER|FOCUS|MOVE|SHOT \d+[^\n—]*)(?= —|\b)', hold, txt)
        new = fix_text(sc, held, 'shot %d (self-audit)' % (b.i + 1), {'third': b.third, 'toward': b.toward, 'centre': b.centre},
                       codes=('F-CENTRE', 'F-THING', 'F-LENS-FACE'))
        for k, v in heads.items():
            new = new.replace(k, v)
        sc.fixes.append(('shot %d' % (b.i + 1), 'SELF-AUDIT', (hit or cam).group(0), 'rewritten in place'))
        return new
    return txt


def tips(sc):
    beats = sc.beats
    out = list(sc.tips)
    if sc.lang == 'zh':
        latin = [b.i + 1 for b in beats if b.get('do') and isinstance(b.get('do'), str) and not RX['han'].search(b['do'])]
        if latin:
            out.append('a Chinese prompt from English free text (beats %s): write do, end, want and feel in Chinese, '
                       'or give them as {"en": ..., "zh": ...}.' % ', '.join(map(str, latin)))
    if len(sc.text or '') > 40000:
        out.append('a long prompt (%d characters): the platform rejects prompts over about 60,000 characters; compare its '
                   'echo with verify-echo after pasting. Nothing is cut.' % len(sc.text))
    inshot = set()
    for b in beats:
        inshot.update(x for x in (b.who, b['with']) if x)
        if sc.blk and sc.mode == 'scene' and b.angle:
            # anyone a shot's frame holds (the one presence source) is in a shot
            inshot.update(frame_present(sc, b, dict(lib()['angles'], **lib()['angles_forced']).get(b.angle) or {'class': 'pass'}))
    for p in sc.cast + sc.extras:
        if p not in inshot:
            out.append('stale lock: %s is in the cast and LOCKS but in no shot.' % p)
    for key in sc.props:
        lab = T(sc.things.get(key, {}).get('tag') or key, 'en')
        if not any(b.thing_key == key or lab in T(b.get('do'), 'en') or key in T(b.get('do'), 'en') for b in beats) and \
                not any((pv or {}).get('holder') for k2, pv in sc.props.items() if k2 == key):
            out.append('stale lock: the prop "%s" is in LOCKS but no beat names it.' % key)
    if sc.weather and sc.weather.get('density') == 'dense' and sc.far:
        out.append('contradiction handled: dense %s against a far figure; each shot keeps a lighter patch around %s.'
                   % (sc.weather.get('kind'), ', '.join(f['who'] for f in sc.far)))
    if sc.place.get('sun') and sc.place.get('hour') in ('night', 'neon'):
        out.append('contradiction: the place has a sun and a %s hour; the sun lines win. Remove one in the bible.' % sc.place['hour'])
    peaks = [b.i + 1 for b in beats if b.get('peak')]
    if len(peaks) > 2:
        out.append('more than two peaks (shots %s): big emotion reads strongest at one or two peaks.' % ', '.join(map(str, peaks)))
    for b in beats:
        st = b.get('state')
        if isinstance(st, dict) and st:
            out.append('state change in beat %d (%s): one state per clip; end this clip at %d s and open the next clip with the new state sheet.'
                       % (b.i + 1, ', '.join('%s → %s' % kv for kv in st.items()), b.ts))
        if b.who in [f['who'] for f in sc.far] and b.lines:
            out.append('beat %d: a far figure speaks; the mouth will not read at that size.' % (b.i + 1))
    holders = {}
    for key, pv in sc.props.items():
        hd = holder(sc, key, len(beats) - 1)
        if hd:
            holders.setdefault((hd, sc.arm_side(hd)), []).append(key)
    for (h, hd), keys in holders.items():
        if hd in ('left', 'right') and len(keys) > 1:
            out.append('contradiction: %s has one hand and holds %s at the end.' % (h, ', '.join(keys)))
    return out


def shot_rows(sc):
    """the shots the prompt renders: every beat in scene mode; in face mode the one push (0 to the end, all the
    lines); in pass mode the brief as one shot. The report, the settings and resolved.json list only these."""
    if sc.mode == 'scene':
        return sc.beats
    b0 = sc.beats[0]
    r = Obj(b0)
    r.i, r.ts, r.te, r.sticky, r.move_text = 0, 0, sc.dur, False, None
    if sc.mode == 'face':
        r.type, r.angle, r.size, r.height, r.move = 'face', 'three_quarter', 'close', 'eye', 'push'
        r.view = 'ana40' if sc.glass == 'anamorphic' else '29'
        r.windows = [w for x in sc.beats for w in (x.windows or [])]
        r.lines = [l for x in sc.beats for l in (x.lines or [])]
        r.line_vo = [v for x in sc.beats for v in ((x.line_vo or []) + [False] * len(x.lines or []))[:len(x.lines or [])]]
    else:
        r.type, r.angle, r.size, r.view, r.height, r.move, r.third, r.setup = 'pass', 'brief', '-', '-', '-', '-', '-', '-'
        r.held_by = 'the brief, word for word'
        if getattr(sc, 'pass_held', None):
            # the placement line after the brief (pass_tail), with the size the brief frames
            r.third = sc.pass_third
            r.size = getattr(sc, 'pass_size', None) or '-'
            r.held_by = 'the brief, word for word; then the frame line: %s' % sc.pass_held
        r.windows, r.lines, r.sig, r.line_vo = [], [], None, []
    return [r]


def end_state(sc):
    beats = sc.beats
    lb = shot_rows(sc)[-1]
    props = {}
    for key, pv in sc.props.items():
        if isinstance(pv, dict):
            props[key] = {'holder': holder(sc, key, len(beats) - 1), 'state': (pv.get('states') or [[None]])[-1][0],
                          'holders': row_holders(sc, key, 0.0, float(sc.dur))}
    last_frame = T(sc.spec.get('end'), sc.lang) or ''
    if not last_frame:
        last_frame = '%s on the %s third' % (lb.who, lb.third)
    out = {'sides': [x for x in sc.order if x in sc.cast], 'place': sc.place_key or T(sc.place.get('name'), 'en'),
           'last': {'angle': lb.angle, 'size': lb.size, 'setup': lb.setup, 'third': lb.third},
           'props': props, 'last_frame': last_frame, 'had_lines': bool(lb.lines),
           'register': sc.register, 'state': sc.spec.get('state') or {},
           'end_action': beat_is_action(beats[-1] if beats else None)}
    if getattr(sc, 'blk', None):
        # positions, facings and presence at the last second carry into the next part
        out['blocking'] = sc.blk.end_state()
        # END's own words and the postures at the last second, so the next generation's opener and START repeat
        # them word for word
        out['blocking_words'] = {'lang': sc.lang, 'items': sc.blk.end_items()}
        out['poses'] = {p: sc.blk.pose(p, sc.dur) for p in sc.blk.tags if sc.blk.pose(p, sc.dur)}
        lbs = [b for b in beats if b.setup in sc.blk.setups]
        if lbs:
            x = lbs[-1]
            out['sides'] = sc.blk.order(x.setup, [p for p in sc.blk.present(x.ts, x.te) if p not in sc.blk.groups], x.te - 0.01)
    out['order'] = out['sides']     # names it `order`; `sides` stays for the 4.0 readers
    return out


def surface_profile(spec, bible):
    """the generation surface. `surface: {"start_frame": false}` by default; the bible's surface, then the spec's, override it field by field."""
    out = {'start_frame': False}
    for src in ((bible or {}).get('surface'), spec.get('surface')):
        if isinstance(src, dict):
            out.update(src)
    out['start_frame'] = bool(out.get('start_frame'))
    return out


def beat_is_action(b):
    """a beat that is action or contact (a blow, a run, a grab, a contact)."""
    return bool(b is not None and (b.type in ('hit', 'chase') or ({'hit', 'run', 'grab'} & set(b.needs or ()))
                                   or isinstance(b.get('contact'), dict)))


def join_route(sc):
    """4.0 B08/B55: the join to the part this one continues. A cut on a change of place, an action or contact opening,
    or when the previous clip ends on action; else an extension after a dialogue, else the last frame. FIRST FRAME is
    written only when the surface passes a start frame (`surface.start_frame`) and the route is last_frame."""
    c = sc.spec.get('continues')
    if not sc.carry:
        if c:
            return {'from': c, 'route': 'cut', 'why': 'the part it continues was not found: a clean cut', 'start_frame': False,
                    'found': False}
        return None
    same_place = sc.carry.get('place') == (sc.place_key or T(sc.place.get('name'), 'en'))
    bs = [b for b in (getattr(sc, 'beats', None) or []) if not b.get('opener_shot')]
    first = bs[0] if bs else None       # the clip opens on its first beat after the 0.5 s opener
    prev_action = sc.carry.get('end_action') if 'end_action' in sc.carry else sc.carry.get('register') == 'action'
    if not same_place:
        route, why = 'cut', 'a change of place: a clean cut'
    elif beat_is_action(first):
        route, why = 'cut', 'the clip opens on action or contact: a clean cut'
    elif prev_action:
        route, why = 'cut', 'the previous clip ends on action: a clean cut'
    elif sc.carry.get('had_lines'):
        route, why = 'extension', 'a dialogue in one place: extend the previous clip forward'
    else:
        route, why = 'last_frame', 'one place: the clip opens where the previous one ends'
    sf = bool((getattr(sc, 'surface', None) or {}).get('start_frame')) and route == 'last_frame'
    if route == 'last_frame' and not sf:
        why += ' (the surface passes no start frame: continuity by the words and the references)'
    return {'from': c, 'route': route, 'why': why, 'start_frame': sf}


SUB_HEAD = re.compile(r'^(ACTION|FRAME|VIEW|CAMERA|LIGHT|WEATHER|FOCUS|MOVE) — ')


def shot_subs(txt):
    """{ACTION: ..., FRAME: ..., ...} of one rendered shot block."""
    out = {}
    for ln in (txt or '').split('\n')[1:]:
        m = SUB_HEAD.match(ln)
        if m:
            out[m.group(1)] = ln
    return out


def people_v2(sc):
    out = {}
    for p in dict.fromkeys(list(sc.cast) + list(sc.extras)):
        if p not in sc.people:
            continue
        P = sc.P(p)
        kind = P.get('kind') or ('animal' if sc.is_animal(p) else 'person')
        if kind not in ('person', 'animal', 'group', 'thing', 'place', 'being'):
            kind = 'person'
        oa = P.get('one_arm') or P.get('hand')
        out[p] = {'name': en_name(sc, p), 'kind': kind, 'count': max(1, int(people_count(sc, p)[0] or 1)),
                  'eyes': canon(P.get('eyes')) or None, 'one_arm': oa if oa in ('left', 'right') else None}
    for f in getattr(sc, 'far', None) or []:
        # a far figure is one of the scene's people (LOCKS counts it), placed by `far`, not the plan
        p = f.get('who')
        if p in sc.people and p not in out:
            P = sc.P(p)
            kind = P.get('kind') if P.get('kind') in ('person', 'animal', 'group', 'thing', 'place', 'being') else 'person'
            out[p] = {'name': en_name(sc, p), 'kind': kind, 'count': max(1, int(people_count(sc, p)[0] or 1)),
                      'eyes': canon(P.get('eyes')) or None, 'one_arm': None, 'far': True}
        elif p in out:
            out[p]['far'] = True
    return out


def shots_v2(sc, blocks):
    """resolved.json v2 shots: the solver's choice with the plan's facts (who is present, who sees whom,
    the screen order, the marks in view), the lines of the shot word for word, the gaze the do names."""
    L = lib()
    ANG = dict(L['angles'], **L['angles_forced'])
    blk = sc.blk
    btext = {k: t for k, t in blocks}
    av = getattr(sc, 'av', None)
    out = []
    for b in shot_rows(sc):
        A = ANG.get(b.angle) or {}
        d = {'i': b.i, 'n': b.i + 1, 'sig': b.sig, 'ts': b.ts, 'te': b.te, 'start': b.ts, 'end': b.te, 'type': b.type,
             'who': b.who, 'to': b['with'],
             'setup': b.setup, 'angle': b.angle, 'angle_class': A.get('class'), 'size': b.size, 'view': b.view,
             'height': b.height, 'move': R6.move_key(b) if (R6.camera() and sc.mode == 'scene') else b.move,
             'third': b.third if b.third in ('left', 'right') else None,
             'held_by': b.held_by if isinstance(b.held_by, str) else None,
             'held_by_kind': getattr(b, 'held_kind', None) if getattr(b, 'held_kind', None) in
             ('person', 'thing', 'landmark', 'fg', 'place', 'none') else None}
        if b.centre:
            d['centre'] = True      # centred on the user's request (`third` keeps the side the plan computes)
        if blk and sc.mode == 'scene' and b.setup in blk.setups and not b.centre:
            gt = natural_third(sc, b, b.get('fwho') or b.who, A)
            if gt:
                d['geo_third'] = gt     # 2.3.0: the third the set-up's own picture gives the face (B-THIRD)
        if blk and sc.mode == 'scene' and b.setup in blk.setups:
            hf = shot_hfov(sc, b)
            bd = blk_shot(sc, b)
            f = blk.shot_fields(dict(bd, setup=b.setup), hf)
            d['present'] = [p for p in f['present'] if p in sc.people]
            if b.angle == 'opener' and sc.opener:
                # who comes in during the first seconds stands at their entry mark in the opener
                d['present'] += [p for p in (sc.opener.get('enter') or {}) if p in sc.people and p not in d['present']]
            inf = set(frame_people(sc, b, A)) if A else set(d['present'])
            # sees and order: the people the frame holds (lint L23 reads them as the frame)
            d['sees'] = {p: v for p, v in f['sees'].items() if p in d['present'] and p in inf}
            d['order'] = [p for p in f['order'] if p in d['present'] and p in inf]
            d['frame_who'], d['frame_to'] = bd['who'], bd['partner']
            d['marks_in_view'] = f['marks_in_view']
            d['behind'] = {p: v for p, v in f['behind'].items() if v}
            d['count'] = f['count']
            d['in_frame'] = shot_modes(sc, b, A) or {}      # the one presence source, per person
        else:
            d['present'] = [p for p in appears_in(sc, b, A) if p in sc.people] if (sc.mode == 'scene' and A) else []
        d['speakers'] = [x for x in dict.fromkeys(onscreen_speakers(b)) if x]
        vb = av['beats'][b.i] if av and b.i < len(av['beats']) and sc.mode == 'scene' else None
        d['listeners'] = [e['who'] for e in (vb.get('listeners') or [])] if vb else []
        g = getattr(b, 'gz', None) or {}
        gl = g.get(sc.lang)
        if b.who and gl and gl[0] in ('text', 'person') and gl[1] != b['with']:
            d['gaze'] = {b.who: gl[1]}
        if b.get('hands_who') and isinstance(b.get('hands'), str):
            d['hands_busy'] = {b.hands_who: b.hands}
        subs = shot_subs(btext.get('SHOT %d' % (b.i + 1), ''))
        d['do_final'] = {sc.lang: (b.get('do_final') or sc.T(b.get('do')) or '')}
        # every second the shot's own words time (do's instants, a blow's contact), one time table
        evt = ([b.event_t] if b.get('event_t') is not None else []) + list(b.evs or [])
        if 'hit' in (b.needs or ()) and b['with']:
            evt.append(contact_t(b))
        d['events'] = [{'t': x, 'text': ''} for x in sorted(set(round(float(y), 2) for y in evt))]
        lines = []
        if av:
            for ln in av['lines']:
                inn = (b.i + 1 in (ln.get('shots') or [])) if ln.get('vo') else ln.get('shot') == b.i + 1
                if inn and isinstance(ln.get('words'), str):
                    lg_ = ln.get('lang') if isinstance(ln.get('lang'), dict) else {}
                    lines.append({'n': ln['n'], 'who': ln.get('who'), 'words': ln['words'], 'a': ln.get('a'),
                                  'b': ln.get('b'), 'vo': bool(ln.get('vo')), 'lang': ln.get('lang_name') or lg_.get('en') or None})
        d['lines'] = [x for x in lines if isinstance(x['a'], (int, float)) and isinstance(x['b'], (int, float))]
        props = []
        tn_ = thing_names(sc)
        for key in sorted(sc.props):
            hd = holder(sc, key, b.i)
            pl_ = prop_place(sc, key, b.te - 0.01)
            if hd or pl_:
                # the prop's names in both languages (L21 reads the build
                # language's, so it fires in Chinese too) and the state row's words at the shot's end
                pl0 = prop_place(sc, key, b.ts + 0.01)
                props.append({'key': key, 'holder': hd, 'where': pl_ or ('hand' if hd else None),
                              'where_start': pl0 or ('hand' if (hd or prop_state_hand(sc, key, b.ts + 0.01)) else None),
                              'names': tn_.get(key) or [key.replace('_', ' ')], 'state': prop_state(sc, key, b.te - 0.01),
                              'holders': row_holders(sc, key, b.ts, b.te)})
        d['props'] = props
        if b.get('peak'):
            d['peak'] = True
        d['insert_hand'] = None
        d['focus'] = subs.get('FOCUS') or None     # the shot's FOCUS words, when it has them
        d['blocks'] = subs
        if R6.camera() and sc.mode == 'scene':
            d['move_40'] = b.move          # the 4.0 solver's choice; `move` holds the v2 move
            d['camera_v2'] = b.get('cam2')
        out.append(d)
    return out


# records of a choice (an angle, a set-up, a move, a partner), not of a text rewrite: resolved v2 lists them apart, so
# the lint's text-fix checks (L07) do not read "three_quarter -> profile" as deleted words
CHOICE_CODES = {'F-SEES', 'F-CARD', 'F-ANGLE', 'F-MOVE', 'F-FG', 'B-OPENER', 'B-GAZE', 'B-GHOST', 'F-SIZE', 'F-VIEW',
                'F-SHOTS', 'F-TIMING', 'F-CUT', 'F-PEAK', 'F-SPLIT', 'SELF-AUDIT', 'F-COUNT', 'F-INSERT', 'F-STICKY',
                'B-SIDES', 'F-LINT', 'S-CUT', 'S-TIMING'}


def resolved_v2(sc, text, blocks, version, findings=None):
    """resolved.json v2: the contract between the engine, the lint and the tests. `bundle` is the version
    number of the written files (v1's `version`)."""
    shots = shots_v2(sc, blocks)
    R = {'version': 2, 'engine': ENGINE_VERSION, 'id': sc.file_id, 'seed_id': sc.id, 'bundle': version, 'lang': sc.lang,
         'layout': sc.layout if sc.mode == 'scene' else None, 'mode': sc.mode, 'dur': sc.dur, 'aspect': sc.aspect,
         'seed': sc.seed, 'register': sc.register, 'genre': sc.genre, 'glass': sc.glass, 'regime': sc.regime,
         'people': people_v2(sc), 'plan': sc.blk.plan_dict() if sc.blk else None,
         'camera_side': sc.blk.side0 if sc.blk else None, 'shots': shots, 'end_state': end_state(sc),
         'join': {'route': (join_route(sc) or {}).get('route'), 'start_frame': bool((join_route(sc) or {}).get('start_frame'))},
         'references': [a[0] for a in (getattr(sc, 'attach', None) or [])],
         'assets': list(sc.assets), 'head_tokens': (sc.head_info or {}).get('head_tokens'), 'head': sc.head_info,
         'blocks': {k: h8(t) for k, t in blocks},
         'fixes': [list(f[:2]) + [str(f[2]), str(f[3])] for f in sc.fixes if f[1] not in CHOICE_CODES],
         'choices': [list(f[:2]) + [str(f[2])[:200], str(f[3])[:200]] for f in sc.fixes if f[1] in CHOICE_CODES],
         'checks': ['%s %s: %s' % (c, w, t) for w, c, t in dict.fromkeys(sc.checks)],
         'lint': findings or []}
    if sc.spec.get('_have') is not None:
        R['have'] = list(sc.spec.get('_have') or [])
    return R


def resolved_json(sc, blocks, version):
    shots = []
    for b in shot_rows(sc):
        shots.append({'n': b.i + 1, 'sig': b.sig, 'type': b.type, 'who': b.who, 'with': b['with'], 'start': b.ts,
                      'end': b.te, 'setup': b.setup, 'angle': b.angle, 'size': b.size, 'view': b.view, 'height': b.height,
                      'move': b.move, 'third': b.third, 'held_by': b.held_by, 'lines': [list(w) for w in b.windows],
                      'line_vo': [bool(v) for v in (b.get('line_vo') or [])][:len(b.windows or [])]})
        if b.centre:
            shots[-1]['centre'] = True      # centred on the user's request
    return {'id': sc.file_id, 'seed_id': sc.id, 'version': version, 'lang': sc.lang, 'aspect': sc.aspect, 'dur': sc.dur, 'seed': sc.seed,
            'register': sc.register, 'genre': sc.genre, 'glass': sc.glass, 'regime': sc.regime, 'shots': shots,
            'blocks': {k: h8(t) for k, t in blocks}, 'end_state': end_state(sc),
            'fixes': [list(f[:2]) + [f[2][:200], f[3][:200]] for f in sc.fixes]}


# ---------------------------------------------------------------- files and versions

def latest_version(out, sid):
    """(version number, prompt path) of the newest bundle of this id in out, or (0, None)."""
    if not out or not os.path.isdir(out):
        return 0, None
    best = (0, None)
    pre = re.compile(r'^' + re.escape(sid) + r'(?:_v(\d+))?\.prompt\.txt$')
    for nm in os.listdir(out):
        m = pre.match(nm)
        if m:
            v = int(m.group(1) or 1)
            if v > best[0]:
                best = (v, os.path.join(out, nm))
    return best


def bundle_name(sid, v):
    return sid if v <= 1 else '%s_v%d' % (sid, v)


def load_prev(out, sid):
    v, p = latest_version(out, sid)
    if not v:
        return None, 0
    rp = os.path.join(out, bundle_name(sid, v) + '.resolved.json')
    try:
        with open(rp, encoding='utf-8') as f:
            return json.load(f), v
    except (OSError, ValueError):
        return None, v


# ---------------------------------------------------------------- cd 1.2.5: a bundle knows the spec it was built from

STAMP_EXT = '.spec.md5'


def spec_stamp(path):
    """The files a build reads, each with the md5 of its content: the spec, its acting file and its bible (a path in
    the spec, or bible.json beside it). JSON is hashed in a canonical form, so spaces and key order do not count.
    One line per file, `md5  name`; '' when the spec cannot be read."""
    if not path or not os.path.isfile(path):
        return ''
    base = os.path.dirname(os.path.abspath(path))

    def one(fp):
        try:
            with open(fp, 'rb') as f:
                data = f.read()
        except OSError:
            return 'missing'
        try:
            data = json.dumps(json.loads(data.decode('utf-8-sig')), ensure_ascii=False, sort_keys=True).encode('utf-8')
        except (ValueError, UnicodeDecodeError):
            pass
        return hashlib.md5(data).hexdigest()

    rows = [(one(path), os.path.basename(path))]
    try:
        with open(path, encoding='utf-8-sig') as f:
            raw = json.load(f)
    except (OSError, ValueError):
        raw = {}
    if isinstance(raw, dict):
        for key in ('acting', 'bible'):
            v = raw.get(key)
            if isinstance(v, str) and v.strip():
                rows.append((one(os.path.join(base, v)), v))
        if 'bible' not in raw and os.path.isfile(os.path.join(base, 'bible.json')):
            rows.append((one(os.path.join(base, 'bible.json')), 'bible.json'))
        elif 'bible' not in raw and not raw.get('quick') and raw.get('mode') != 'pass':
            default = AR.default_bible(base)
            if default:
                rows.append((one(os.path.join(base, default)), default))
    return ''.join('%s  %s\n' % r for r in rows)


def stamp_diff(old, new):
    """the names of the files whose md5 differs between two stamps (a file in only one of them counts)."""
    def rows(t):
        return dict((ln.split('  ', 1)[1], ln.split('  ', 1)[0]) for ln in (t or '').splitlines() if '  ' in ln)
    a, b = rows(old), rows(new)
    return [k + (' (missing)' if b.get(k) == 'missing' else ' (new)' if k not in a else ' (no longer read)' if k not in b else '')
            for k in list(dict.fromkeys(list(a) + list(b))) if a.get(k) != b.get(k)]


def write_stamp(sc, out, name):
    st = spec_stamp((getattr(sc, 'spec', None) or {}).get('_spec_path'))
    if not st:
        return
    fp = os.path.join(out, name + STAMP_EXT)
    try:
        with open(fp, encoding='utf-8') as f:
            if f.read() == st:
                return
    except OSError:
        pass
    with open(fp, 'w', encoding='utf-8') as f:
        f.write(st)


def clear_blocked(out, fid):
    """a build that passed removes the blocked files of an earlier build: <id>.blocked.* then means "the last build was
    blocked", which `deliver` and hf_request.py read."""
    for ext in ('.blocked.prompt.txt', '.blocked.settings.json'):
        try:
            os.remove(os.path.join(out, fid + ext))
        except OSError:
            pass


def stale_reasons(spec_path, out, fid):
    """Why the latest bundle of fid is not the build of the spec as it is now: [] when it is. A blocked build newer than
    the bundle, or a spec, acting file or bible that changed after it."""
    v, ppath = latest_version(out, fid)
    if not v:
        return []
    why = []
    bp = os.path.join(out, fid + '.blocked.prompt.txt')
    try:
        if os.path.getmtime(bp) >= os.path.getmtime(ppath):
            why.append('the last build of this spec was blocked (%s names the fields), so %s is an earlier build'
                       % (os.path.basename(bp), os.path.basename(ppath)))
    except OSError:
        pass
    try:
        with open(os.path.join(out, bundle_name(fid, v) + STAMP_EXT), encoding='utf-8') as f:
            old = f.read()
    except OSError:
        old = None
    if old is not None and spec_path:
        ch = stamp_diff(old, spec_stamp(spec_path))
        if ch:
            why.append('%s changed after %s was built' % (', '.join(ch), os.path.basename(ppath)))
    return why


PAYLOAD_KEYS = ('model', 'mode', 'duration', 'resolution', 'aspect_ratio', 'medias')


def call_changes(sc, text, attach, out, v):
    """cd 1.2.5: the same prompt text with another generation call (length, aspect, resolution, the pictures attached):
    ['duration 5 → 8', ...], or [] when the call is the same. Read from the bundle's payload.json (its settings.json
    when the payload is missing)."""
    new = payload(sc, text, attach)
    name = bundle_name(sc.file_id, v)
    old = None
    try:
        with open(os.path.join(out, name + '.payload.json'), encoding='utf-8') as f:
            old = json.load(f)
    except (OSError, ValueError):
        try:
            with open(os.path.join(out, name + '.settings.json'), encoding='utf-8') as f:
                st = json.load(f)
            old = dict(new, duration=st.get('duration'), aspect_ratio=st.get('aspect'), resolution=st.get('resolution'))
        except (OSError, ValueError):
            return []
    if not isinstance(old, dict):
        return []
    out_ = []
    if AR.saved_snapshot(out, name) != getattr(sc, 'asset_snapshot', None):
        out_.append('project asset versions')
    for k in PAYLOAD_KEYS:
        if old.get(k) != new.get(k):
            if k == 'medias':
                out_.append('the pictures attached')
            else:
                out_.append('%s %s → %s' % (k, old.get(k), new.get(k)))
    return out_


def write_bundle(sc, text, blocks, attach, out, dry=False):
    v, ppath = latest_version(out, sc.file_id)
    prev_text = None
    if ppath:
        try:
            with open(ppath, encoding='utf-8') as f:
                prev_text = f.read()
        except OSError:
            prev_text = None
    changed = call_changes(sc, text, attach, out, v) if (prev_text == text and v) else []
    if changed:
        # cd 1.2.5: the prompt text is the same and the generation call is not: a new version, so the settings and
        # the payload a request is made from are never those of the earlier call
        sc.tips.append('the prompt text is the same as %s, and the generation call changed (%s): a new version is '
                       'written with these settings' % (bundle_name(sc.file_id, v), '; '.join(changed)))
    if prev_text == text and not changed:
        # 2.2.0: the same prompt with a new end state (a facing changed, nothing printed changed): the resolved plan is
        # rewritten in place, so the next part's `continues` starts from it; the prompt keeps its version
        if not dry:
            rp = os.path.join(out, bundle_name(sc.file_id, v) + '.resolved.json')
            try:
                with open(rp, encoding='utf-8') as f:
                    old = json.load(f)
            except (OSError, ValueError):
                old = None
            new = resolved_v2(sc, text, blocks, v, findings=getattr(sc, 'lint_findings', None))
            if isinstance(old, dict) and old.get('end_state') != new.get('end_state'):
                with open(rp, 'w', encoding='utf-8') as f:
                    json.dump(new, f, ensure_ascii=False, indent=1)
                    f.write('\n')
                sc.tips.append('the prompt is unchanged, but the end state changed (a facing or a spot): %s.resolved.json is '
                               'rewritten, so a part that `continues` this one starts from it' % bundle_name(sc.file_id, v))
            # cd 1.2.6: the files beside the prompt are those of this build too: a settings file or a shot list written by an
            # earlier engine, or before a change that left the prompt and the call as they were, is written again
            nm = bundle_name(sc.file_id, v)
            fresh = []
            for ext, body in (('.settings.json', json.dumps(settings(sc, attach), ensure_ascii=False, indent=1) + '\n'),
                              ('.shots.md', shots_md(sc, attach)), ('.refs.txt', refs_txt(sc, attach))):
                fp = os.path.join(out, nm + ext)
                try:
                    with open(fp, encoding='utf-8') as f:
                        same = f.read() == body
                except OSError:
                    same = False
                if not same:
                    with open(fp, 'w', encoding='utf-8') as f:
                        f.write(body)
                    fresh.append(nm + ext)
            if fresh:
                sc.tips.append('the prompt is unchanged; %s %s written again from this build' % (', '.join(fresh), 'is' if len(fresh) == 1 else 'are'))
            write_stamp(sc, out, bundle_name(sc.file_id, v))     # cd 1.2.5: this bundle is the build of the spec as it is now
            clear_blocked(out, sc.file_id)
        return v, False
    nv = v + 1
    if dry:
        return nv, True
    os.makedirs(out, exist_ok=True)
    name = bundle_name(sc.file_id, nv)
    with open(os.path.join(out, name + '.prompt.txt'), 'w', encoding='utf-8') as f:
        f.write(text)
    with open(os.path.join(out, name + '.refs.txt'), 'w', encoding='utf-8') as f:
        f.write(refs_txt(sc, attach))
    with open(os.path.join(out, name + '.settings.json'), 'w', encoding='utf-8') as f:
        json.dump(settings(sc, attach), f, ensure_ascii=False, indent=1)
        f.write('\n')
    with open(os.path.join(out, name + '.resolved.json'), 'w', encoding='utf-8') as f:
        json.dump(resolved_v2(sc, text, blocks, nv, findings=getattr(sc, 'lint_findings', None)), f, ensure_ascii=False, indent=1)
        f.write('\n')
    # the exact call body and its md5; A14: the plain shot list
    pl = json.dumps(payload(sc, text, attach), ensure_ascii=False, indent=1) + '\n'
    with open(os.path.join(out, name + '.payload.json'), 'w', encoding='utf-8') as f:
        f.write(pl)
    with open(os.path.join(out, name + '.payload.md5'), 'w', encoding='utf-8') as f:
        f.write('%s  %s.payload.json\n%s  %s.prompt.txt\n' % (hashlib.md5(pl.encode('utf-8')).hexdigest(), name,
                                                            hashlib.md5(text.encode('utf-8')).hexdigest(), name))
    with open(os.path.join(out, name + '.shots.md'), 'w', encoding='utf-8') as f:
        f.write(shots_md(sc, attach))
    srt = lines_srt(sc)
    if srt:
        # 2.3.0: the glosses of the lines, timed, for subtitles at the edit (never in the prompt)
        with open(os.path.join(out, name + '.lines.srt'), 'w', encoding='utf-8') as f:
            f.write(srt)
    if getattr(sc, 'crowd_edit', None):
        # the crowd card's edit prompt, next to the bundle
        with open(os.path.join(out, sc.file_id + '.crowd_edit.txt'), 'w', encoding='utf-8') as f:
            f.write(sc.crowd_edit + '\n')
    write_stamp(sc, out, name)
    clear_blocked(out, sc.file_id)
    return nv, True


def payload(sc, text, attach):
    """the exact body of the generation call: model, mode, duration, resolution, aspect ratio, the prompt as
    written, and one image reference per attached picture in the order of the REFERENCES block."""
    P = lib()['v40_auto']['payload']
    return {'model': P['model'], 'mode': P['mode'], 'duration': sc.dur, 'resolution': sc.res, 'aspect_ratio': sc.aspect,
            'prompt': text, 'medias': [{'role': P['role'], 'value': tag} for tag, role, what in attach]}


def _cell(x):
    return re.sub(r'\s+', ' ', str(x or '')).replace('|', '/').strip()


def line_glosses(sc):
    """2.3.0: {(speaker, line as spoken): gloss} from the spec's say items: a line's meaning for the edit's subtitles
    (never in the prompt)."""
    out = {}
    for b in sc.spec.get('beats') or []:
        if not isinstance(b, dict):
            continue
        say = b.get('say')
        items = [say] if isinstance(say, dict) and 'line' in say else (say if isinstance(say, list) else [])
        for it in items:
            if isinstance(it, dict) and 'line' in it and it.get('gloss'):
                g = T(it['gloss'], 'en') or T(it['gloss'], 'zh')
                line = (sc.T(it['line']) if isinstance(it['line'], (str, dict)) else str(it['line'])).strip()
                if g and line:
                    out[(it.get('who') or b.get('who'), line)] = re.sub(r'\s+', ' ', g).strip()
    return out


def gloss_of(G_, sp, line):
    return G_.get((sp, (line or '').strip())) or next((g for (w, l), g in G_.items() if l == (line or '').strip()), '')


def srt_time(t):
    ms = int(round(max(0.0, float(t)) * 1000))
    return '%02d:%02d:%02d,%03d' % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def lines_srt(sc):
    """2.3.0: <id>.lines.srt: each line that carries a `gloss`, from its start second to the end of its window, its
    gloss as the subtitle; '' when no line has one."""
    G_ = line_glosses(sc)
    if not G_:
        return ''
    rows = []
    for b in shot_rows(sc):
        for (sp, line, how), win in zip(b.lines or [], b.windows or []):
            g = gloss_of(G_, sp, line)
            if g and win and isinstance(win[0], (int, float)):
                rows.append((float(win[0]), float(win[1]) if isinstance(win[1], (int, float)) else float(win[0]) + 2.0, g))
    rows.sort(key=lambda r: r[0])
    out = []
    for n, (a, e, g) in enumerate(rows, 1):
        out += [str(n), '%s --> %s' % (srt_time(a), srt_time(max(e, a + 0.5))), g, '']
    return '\n'.join(out)


def shots_md(sc, attach):
    """the plain shot list a user reads instead of the prompt: seconds, the shot in plain film words, who is in
    the frame, what happens and the line, from the resolved shots. The language comes from the user's table (en only;
    --user-lang names another, and its table is a hook for later)."""
    SL = lib()['v40_auto']['shotlist']
    ul = sc.spec.get('_user_lang') or 'en'
    W = SL.get(ul) if isinstance(SL.get(ul), dict) else SL['en']
    out = [fill(W['title'], id=sc.file_id), '',
           fill(W['head'], aspect=sc.aspect, dur=sc.dur, n=len(shot_rows(sc)), mode=sc.mode, lang=sc.lang,
                refs=', '.join(a[0] for a in attach) or '-'), '']
    if ul not in SL:
        out += [fill(SL['en']['no_table'], lang=ul), '']
    out.append('| ' + ' | '.join(W['cols']) + ' |')
    out.append('|' + '---|' * len(W['cols']))
    bst = brief_shot_texts(sc) if sc.mode == 'pass' else []
    if len(bst) > 1:        # 1.2.5: a hand-written brief of several shots lists its own shots, not one row for the whole text
        out[2] = fill(W['head'], aspect=sc.aspect, dur=sc.dur, n=len(bst), mode=sc.mode, lang=sc.lang,
                      refs=', '.join(a[0] for a in attach) or '-')
        num = lambda x: ('%g' % x)
        for i, (a, b, txt) in enumerate(bst, 1):
            who = ', '.join(dict.fromkeys(re.findall(r'@[A-Za-z0-9_]+', txt))) or W['nobody']
            cell = txt.replace('|', '/').replace('\n', ' ')
            out.append('| %d | %s–%s | the brief, as written | %s | %s | - |' % (i, num(a), num(b), who, cell))
        return '\n'.join(out) + '\n'
    ANG = dict(lib()['angles'], **lib()['angles_forced'])
    for b in shot_rows(sc):
        A = ANG.get(b.angle, {'class': 'pass'})
        who = b.who or ''
        near = b['with'] or ''
        if on_swapped(sc, b):
            who, near = b.get('fwho') or who, b.get('fnear') or near     # 2.4.2: force.on frames another face
        thing = (T(sc.things[b.thing_key].get('name'), 'en') if b.thing_key else canon(b.thing_c)) or ''
        shot = [W['sizes'].get(b.size, str(b.size))]
        aw = W['angles'].get(b.angle)
        if aw:
            shot.append(fill(aw, who=who or W['nobody'], near=near or W['nobody'], thing=thing or who))
        if cam_v2(sc):      # the camera-v2 move the prompt's CAMERA line uses, never the v1 move
            mw = R6.camera_label(sc, b, 'en')
        else:
            mw = W['moves'].get(b.move, str(b.move or '').replace('_', ' '))
        if mw:
            shot.append(mw)
        if b.setup in sc.setups:
            su = sc.setups[b.setup]
            where = re.sub(r'^\s*from\s+', '', (su.get('en') if isinstance(su, dict) else '') or canon(su.get('text')) or b.setup)
            shot.append(fill(W['setup'], where=where, k=b.setup))
        if sc.mode == 'scene':
            ppl = frame_present(sc, b, A) if b.who else []
        else:
            ppl = [x for x in dict.fromkeys([b.who] + list(sc.cast)) if x]
        if sc.mode == 'pass':
            what = canon(sc.spec.get('brief'))
        elif sc.mode == 'face':
            what = ' '.join(canon(x.get('do')) for x in sc.beats if canon(x.get('do')))
        else:
            what = canon(b.get('do'))
        lines = []
        gl = line_glosses(sc)
        for (sp, line, how), win, vo in zip(b.lines or [], b.windows or [], (b.get('line_vo') or []) + [False] * len(b.lines or [])):
            g = gloss_of(gl, sp, line)
            lines.append(fill(W['vo' if vo else 'line'], who=sp, line=line, a=win[0], b=win[1]) +
                         (fill(W.get('gloss') or SL['en']['gloss'], gloss=g) if g else ''))
        out.append('| %d | %s–%s | %s | %s | %s | %s |' % (b.i + 1, b.ts, b.te, _cell('; '.join(shot)), _cell(', '.join(ppl) or W['nobody']),
                                                         _cell(what), _cell(' / '.join(lines))))
    return '\n'.join(out) + '\n'


def cmd_verify_echo(a):
    """compare the server's echo of the prompt with the payload: IDENTICAL, or the first differing character.
    4.0.2: the first argument is a payload file or a bundle id; an id is looked up in --out (out/ by
    default): the delivered <id>.final.payload.json first, else the newest <id>[_vN].payload.json."""
    if not os.path.isfile(a.payload) and not a.payload.endswith('.json'):
        out = getattr(a, 'out', None) or 'out'
        cand = os.path.join(out, a.payload + '.final.payload.json')
        if not os.path.isfile(cand):
            v, _ = latest_version(out, a.payload)
            cand = os.path.join(out, bundle_name(a.payload, v) + '.payload.json') if v else cand
        if not os.path.isfile(cand):
            print('verify-echo: no payload of %s in %s; build it first or give the payload file.' % (a.payload, out))
            return 2
        a.payload = cand
    try:
        with open(a.payload, encoding='utf-8') as f:
            want = json.load(f).get('prompt', '')
        with open(a.echo, encoding='utf-8-sig') as f:
            raw = f.read()
    except (OSError, ValueError, AttributeError) as e:
        print('verify-echo: could not read the files (%s).' % e)
        return 2
    got = raw
    try:
        d = json.loads(raw)
        if isinstance(d, str):
            got = d
        elif isinstance(d, dict):
            for path in (('prompt',), ('params', 'prompt'), ('input', 'prompt'), ('arguments', 'prompt')):
                node = d
                for k in path:
                    node = node.get(k) if isinstance(node, dict) else None
                if isinstance(node, str):
                    got = node
                    break
    except ValueError:
        pass
    if got == want:
        print('IDENTICAL (%d characters, md5 %s)' % (len(want), hashlib.md5(want.encode('utf-8')).hexdigest()))
        return 0
    if got.rstrip() == want.rstrip():
        print('IDENTICAL apart from the trailing whitespace (%d characters)' % len(want.rstrip()))
        return 0
    k = 0
    while k < min(len(got), len(want)) and got[k] == want[k]:
        k += 1
    line = want.count('\n', 0, k) + 1
    col = k - (want.rfind('\n', 0, k) + 1) + 1
    print('DIFFERENT at character %d (line %d, column %d): payload "…%s…", echo "…%s…"' % (
        k, line, col, want[max(0, k - 20):k + 20].replace('\n', ' / '), got[max(0, k - 20):k + 20].replace('\n', ' / ')))
    return 1


def refs_txt(sc, attach):
    lines = ['%s · references to attach, in this order (%s):' % (sc.file_id, 'the order the brief names them' if (getattr(sc, 'mode', '') == 'pass' and pass_own_refs(sc)) else 'the bible\'s order, the same in every part of the film')]
    for i, (tag, role, what) in enumerate(attach):
        lines.append('%d  %-18s %-9s %s' % (i + 1, tag, role, what))
    if not attach:
        lines.append('(none: text only)')
    if sc.assets:
        lines.append('')
        lines.append('Make before the first take (the card picture > an attached sheet > the words):')
        for a in sc.assets:
            lines.append('- ' + a)
    return '\n'.join(lines) + '\n'


def settings(sc, attach):
    snap = getattr(sc, 'asset_snapshot', None)
    return {**({'asset_snapshot': snap} if snap is not None else {}), 'id': sc.file_id, 'engine': ENGINE_VERSION, 'duration': sc.dur, 'aspect': sc.aspect, 'resolution': sc.res, 'model': 'Seedance 2.5',
            'audio': 'off' if sc.spec.get('quick') is True and sc.spec.get('silent') else 'on: dialogue, ambience and effects', 'lang': sc.lang,
            'shots': len(brief_shots(sc)) if (sc.mode == 'pass' and len(brief_shots(sc)) > 1) else len(shot_rows(sc)),
            'cuts': [b.te for b in sc.beats[:-1]] if sc.mode == 'scene' else
                    ([(int(a) if a == int(a) else a) for a, _ in brief_shots(sc)[1:]] if sc.mode == 'pass' else []), 'references': [a[0] for a in attach],
            'assets_needed': list(sc.assets), 'checks': ['%s %s: %s' % (c, w, t) for w, c, t in dict.fromkeys(sc.checks)],
            'mode': sc.mode, 'join': join_route(sc), 'surface': getattr(sc, 'surface', None),
            'layout': sc.layout if sc.mode == 'scene' else None, 'head': getattr(sc, 'head_info', None),
            'lint': [{'code': f['code'], 'severity': f['severity'], 'shot': f.get('shot'), 'msg': f['msg']}
                     for f in getattr(sc, 'lint_findings', None) or []],
            'lint_passes': getattr(sc, 'lint_passes', 0), 'lint_exclusions': {str(k): v for k, v in (getattr(sc, 'lint_excl', None) or {}).items()}}


# ---------------------------------------------------------------- the report

COLS = ' #  time   beat       who        su angle          size   view  height   move             3rd held by'


def cam_v2(sc):
    """True when the camera-v2 plan writes the CAMERA lines (the table and the shots.md then name its move)."""
    return bool(R6.camera()) and sc.mode == 'scene'


def move_col(sc, b):
    """the move the prompt's CAMERA line uses: the camera-v2 move (locked, push, follow_..., the carried move)
    when camera v2 is on, else the v1 move."""
    if b.move_text:
        return 'force:text'
    if cam_v2(sc):
        return R6.move_key(b)[3:] if R6.move_key(b).startswith('v2_') else R6.move_key(b)
    return b.move


def table(sc):
    rows = [COLS]
    for b in shot_rows(sc):
        rows.append('%2d  %-6s %-10s %-10s %-2s %-14s %-6s %-5s %-8s %-16s %-3s %s%s' % (
            b.i + 1, '%s–%s' % (WR._clock(sc, b.ts), WR._clock(sc, b.te)), b.type[:10], (b.who or '')[:10], b.setup, b.angle, b.size, b.view,
            b.height, move_col(sc, b), 'C' if b.centre else {'left': 'L', 'right': 'R'}.get(b.third, '-'),
            T(b.held_by, 'en')[:38] if sc.lang == 'en' else (b.held_by or '')[:20], ' *' if b.sticky else ''))
    return '\n'.join(rows)


REPORT_FULL = os.environ.get('G40_REPORT', '').lower() == 'full'   # cd 1.2.4: --verbose or G40_REPORT=full


def report(sc, text, blocks, wrote, version, out, t_total, prev_res=None, show_only=False):
    """cd 1.2.4: the full report always goes to out/<bundle>.report.txt; stdout gets the tiered one (ERROR,
    QUESTION, ASSET, urgent lines in full; CHECKs and NOTES as one count line each) unless --verbose."""
    lines = []
    _report_lines(lines.append, sc, text, blocks, wrote, version, out, t_total, prev_res, show_only)
    rpath = os.path.join(out, bundle_name(sc.file_id, version) + '.report.txt') if out and not show_only else None
    if rpath:
        try:
            with open(rpath, 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(lines) + '\n')
        except OSError:
            rpath = None
    if REPORT_FULL or show_only:
        for ln in lines:
            print(ln)
        return
    head, fix, tail, chk, nts = [], [], [], [], []
    sec = 'head'
    for ln in lines:
        if ln.startswith('FIX BEFORE DELIVERING'):
            sec = 'fix'
            continue
        if ln == 'NOTES:':
            sec = 'notes'
            continue
        if ln.startswith(('prompt:', 'wrote ', 'unchanged:', 'time:')):
            sec = 'tail'
        if sec == 'head':
            head.append(ln)
        elif sec == 'fix':
            if ln.startswith('  CHECK '):
                chk.append(ln.split()[1])
            else:
                fix.append(ln)
        elif sec == 'notes':
            nts.append(ln)
        else:
            tail.append(ln)
    must = [ln for ln in fix if ln.startswith(('  ERROR', '  QUESTION', '  ASSET', '  BLOCKED', '  contradiction', '  stale lock', '  state change'))]
    for ln in head:
        print(ln)
    print('MUST FIX (%d):%s' % (len(must), '' if must else ' nothing'))
    for ln in fix:
        if not ln.startswith('  inventory') and not ln.startswith('  ' + 'no inventory'):
            print(ln)
    if chk:
        cnt = {}
        for c in chk:
            cnt[c] = cnt.get(c, 0) + 1
        print('CHECKS (%d, advisory: act on one only when it names a real fault): %s' % (
            len(chk), ', '.join('%s×%d' % (c, n) if n > 1 else c for c, n in cnt.items())))
    if nts:
        print('NOTES: %d (what the script changed)' % len(nts))
    for ln in tail:
        print(ln)
    if chk or nts:
        print('full report: %s' % (rpath or 'build again with --verbose'))


def _report_lines(p, sc, text, blocks, wrote, version, out, t_total, prev_res=None, show_only=False):
    p('scene %s · mode %s · %s · %s · %d s%s · %s · %s · %s · glass %s · seed %s · engine %s' % (
        sc.file_id, sc.mode, sc.lang, sc.aspect, sc.dur, (' (%s)' % sc.dur_reason) if sc.dur_reason else '', sc.regime, sc.register,
        sc.genre, sc.glass, sc.seed, ENGINE_VERSION))
    p(table(sc))
    if any(b.sticky for b in shot_rows(sc)):
        p('  * kept from the previous build (sticky)')
    if show_only:
        p('time: %.3f s' % t_total)
        return
    if prev_res:
        old = {s['n']: s for s in prev_res.get('shots', [])}
        ch = []
        for b in shot_rows(sc):
            o = old.get(b.i + 1)
            if not o or any(o.get(k) != b.get(k) for k in ('setup', 'angle', 'size', 'view', 'height', 'move', 'third')):
                ch.append(b.i + 1)
        ob = prev_res.get('blocks', {})
        bch = [k for k, t in blocks if ob.get(k) != h8(t)]
        p('changed vs v%d: shots %s; blocks %s' % (prev_res.get('bundle', prev_res.get('version', 1)), ', '.join(map(str, ch)) or 'none',
                                                   ', '.join(bch) or 'none'))
    fx = []
    for where, code, before, after in sc.fixes:  # one line per field and code: first before, last after
        if fx and fx[-1][0] == where and fx[-1][1] == code:
            fx[-1][3] = after
        elif (where, code, before) not in [(f[0], f[1], f[2]) for f in fx]:
            fx.append([where, code, before, after])
    tp = tips(sc)
    urgent = [t for t in tp if t.startswith(('contradiction:', 'stale lock:', 'state change'))]
    notes = [t for t in tp if t not in urgent]
    # FIX BEFORE DELIVERING: what needs the user or a picture; NOTES: what the script did
    checks = list(dict.fromkeys(sc.checks))
    lerr = getattr(sc, 'lint_errors', None) or []
    # every QUESTION, ASSET and CHECK is printed here; nothing is cut from the report
    n_fix = len(sc.asks) + len(sc.assets) + len(urgent) + len(checks) + len(lerr)
    adv = list(dict.fromkeys(getattr(sc, 'advice', None) or []))
    if getattr(sc, 'rewrite', 'fix') == 'advise':
        p('KEPT AS WRITTEN (%d) · rewrite: advise · the words and forced choices of the spec stayed; the engine would have '
          'changed these. Change one only when the words were your own or the user agrees:%s' % (len(adv), '' if adv else ' nothing'))
        for where, code, before, after in adv:
            if after:
                p('  ADVICE %-11s %s: %s → %s' % ((code, where) + _diff_short(before, after)))
            else:
                p('  ADVICE %-11s %s: %s' % (code, where, _short(before, 240)))
        cw = getattr(sc, 'cam_words', None) or []
        if cw:
            seen = list(dict.fromkeys(cw))
            p('CAMERA WORDS (%d) · a camera noun of the brief is written as the view (`keep: ["F-DRAW"]` leaves them): %s'
              % (len(cw), '; '.join('%s → %s%s' % (a_, b_, (' ×%d' % cw.count((a_, b_))) if cw.count((a_, b_)) > 1 else '')
                                    for a_, b_ in seen)))
    p('FIX BEFORE DELIVERING (%d):%s' % (n_fix, '' if n_fix else ' nothing'))
    for f in lerr:
        h = f.get('hint') or {}
        fld = h.get('field') or (h.get('translate') or {}).get('field') or (('engine: %s' % h['engine_bug']) if h.get('engine_bug') else '-')
        p('  ERROR %-11s %s: %s (field: %s)' % (f['code'], ('shot %d' % f['shot']) if f.get('shot') else '-', f['msg'][:200], fld))
    if lerr:
        p('  BLOCKED: no deliverable prompt; %s.blocked.prompt.txt carries these errors above the prompt (exit 3)' % sc.file_id)
    for q, a in sc.asks:
        p('  QUESTION: %s' % q)
        p('    built with: %s' % a)
    for a in sc.assets:
        p('  ASSET: ' + a)
    if hasattr(sc, 'have'):
        AA = lib()['v40_auto']['assets']
        p('  ' + (fill(AA['inventory'], n=len(sc.have)) if sc.have_given else AA['no_inventory']))
    for where, code, what in checks:
        p('  CHECK %-11s %s: %s' % (code, where, what))
    for t in urgent:
        p('  ' + t)
    p('NOTES:')
    jr = join_route(sc)
    if jr:
        p('  %-22s %-11s %s from %s: %s; start frame %s' % ('join', 'JOIN', jr['route'], jr['from'], jr['why'],
                                                         'passed' if jr.get('start_frame') else 'not passed'))
    by_code = {}
    for where, code, before, after in fx:
        by_code.setdefault(code, []).append((where, before, after))
    for code, items in by_code.items():
        for where, before, after in items[:10]:
            if isinstance(before, str) and isinstance(after, str) and (len(before) > 70 or len(after) > 70) \
                    and before[:40] == after[:40]:
                p('  %-22s %-11s %s → %s' % ((where[:22], code) + _diff_short(before, after, n=70)))
                continue
            p('  %-22s %-11s %s → %s' % (where[:22], code, _short(before), _short(after)))
        if len(items) > 10:
            p('  %-22s %-11s … and %d more' % ('', code, len(items) - 10))
    for who, shots in sorted(sc.anatomy_shots.items()):
        p('  %-22s %-11s %s' % (who, 'F-ANATOMY', 'anatomy line in shots ' + ', '.join(map(str, shots))))
    lnotes = [(w, x) for w, x in sc.lang_notes if x not in place_en_texts(sc)[0]]     # 2.3.2: the place plan: one NOTE
    for where, txt in lnotes[:10]:
        p('  %-22s %-11s %s' % (where[:22], 'F-LANG', 'no %s text; the %s text is used: %s' % (sc.lang, other_lang(sc.lang), _short(txt, 50))))
    if len(lnotes) > 10:
        p('  %-22s %-11s … and %d more' % ('', 'F-LANG', len(lnotes) - 10))
    for t in notes[:10]:
        p('  tip: ' + t)
    if len(notes) > 10:
        p('  … and %d more tips' % (len(notes) - 10))
    chars = len(text)
    p('prompt: %d characters · md5 %s (for the echo check after pasting)' % (chars, hashlib.md5(text.encode('utf-8')).hexdigest()[:8]))
    if wrote and getattr(sc, 'lint_errors', None):
        p('wrote %s/%s.blocked.prompt.txt, .blocked.settings.json (blocked: %d lint error%s)' % (
            out, sc.file_id, len(sc.lint_errors), '' if len(sc.lint_errors) == 1 else 's'))
    elif wrote:
        nm = bundle_name(sc.file_id, version)
        p('wrote %s/%s.prompt.txt, .refs.txt, .settings.json, .resolved.json, .payload.json (+ .payload.md5), .shots.md%s%s' % (
            out, nm, ', .lines.srt (the lines\' glosses, for subtitles)' if line_glosses(sc) else '',
            (', %s.crowd_edit.txt' % sc.file_id) if getattr(sc, 'crowd_edit', None) else ''))
    else:
        p('unchanged: %s/%s.prompt.txt is already this text' % (out, bundle_name(sc.file_id, version)))
    p('time: %.3f s' % t_total)


def _diff_short(a, b, ctx=14, n=110):
    """the two texts cut to where they differ, with a few characters of context (a long field shows its changed
    words, not its first line twice)."""
    a, b = str(a).replace('\n', ' '), str(b).replace('\n', ' ')
    if len(a) <= n and len(b) <= n:
        return '"%s"' % a, '"%s"' % b
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    j = 0
    while j < min(len(a), len(b)) - i and a[len(a) - 1 - j] == b[len(b) - 1 - j]:
        j += 1
    lo = max(0, i - ctx)

    def cut(t):
        hi = min(len(t), len(t) - j + ctx)
        mid = t[lo:hi]
        if len(mid) > n:
            mid = mid[:n - 1] + '…'
        return '"%s%s%s"' % ('…' if lo else '', mid, '…' if hi < len(t) else '')
    return cut(a), cut(b)


def _short(s, n=70):
    s = str(s).replace('\n', ' ')
    return '"' + (s if len(s) <= n else s[:n - 1] + '…') + '"'


# ---------------------------------------------------------------- 4.0 B21: the input schema (standard library only)
# A JSON-schema-like subset: type (string, number, integer, boolean, null, object, array, text = a string or
# {"en", "zh"}, any; or a list of them), enum, properties, additionalProperties, items, minimum, maximum, required,
# and `coerce`: an array of text given as one text ({"en", "zh"} or a string) is read as a list of one, with a NOTE.
# Unknown fields are allowed (a bible carries notes of its own); a known field with a wrong type or value stops the
# build with exit 2 and the field's path.

_SCHEMA = None


def schema40():
    global _SCHEMA
    if _SCHEMA is not None:
        return _SCHEMA
    L = lib()

    def keys(d):
        return [k for k in d if k != 'status']

    def D(sch, doc):
        return dict(sch, doc=doc)
    TEXT = {'type': ['text', 'null']}
    TEXTS = {'type': 'array', 'items': TEXT, 'coerce': True}
    STR = {'type': 'string'}
    OSTR = {'type': ['string', 'null']}
    BOOL = {'type': 'boolean'}
    NUM = {'type': 'number'}
    SIDE = {'enum': ['left', 'right', None]}
    weather = {'type': ['object', 'null'], 'properties': {
        'kind': {'enum': keys(L['weather']['kinds'])}, 'density': {'enum': list(L['weather']['density_words'])},
        'dir': {'type': ['number', 'string']}, 'debris': TEXT}}
    person = {'type': 'object', 'properties': {
        'name': TEXT, 'tag': TEXT, 'pronoun': {'enum': list(L['words']['pron'])}, 'sheet': OSTR, 'ref': TEXT, 'anchor': TEXT,
        'costume': TEXT, 'anatomy': TEXT, 'anatomy_far': TEXT, 'staging': TEXT, 'hand_look': TEXT, 'design': TEXT,
        'hand': SIDE, 'one_arm': SIDE, 'handed': SIDE,
        'kind': {'enum': ['person', 'animal', 'group', 'stranger', None]}, 'count': {'type': 'integer', 'minimum': 1},
        'species': TEXT, 'voice': TEXT, 'speech': STR, 'accent': TEXT, 'behaviour': TEXT, 'cloth': TEXT, 'eyes': TEXT, 'age': TEXT,
        'camera_height': {'enum': keys(L['heights']) + [None]}, 'inert': {'type': ['boolean', 'null']},
        'floats': BOOL, 'foreground': BOOL, 'anatomy_class': {'enum': ['hoofed', 'pawed', None]},
        'states': {'type': 'object', 'additionalProperties': {'type': 'object', 'properties': {
            'sheet': OSTR, 'text': TEXT, 'anatomy': TEXT, 'anatomy_far': TEXT, 'behaviour': TEXT, 'staging': TEXT,
            'voice': TEXT, 'costume': TEXT, 'inert': {'type': ['boolean', 'null']},
            'ref': TEXT, 'anchor': TEXT, 'age': TEXT}}},      # a state may carry its own identity texts
        'costumes': {'type': 'object', 'additionalProperties': {'type': 'object', 'properties': {
            'sheet': OSTR, 'text': TEXT, 'tag': TEXT}}}}}
    thing = {'type': 'object', 'properties': {
        'name': TEXT, 'tag': TEXT, 'sheet': OSTR, 'design': TEXT, 'scale': TEXT, 'count': {'type': 'integer', 'minimum': 0},
        'physics': TEXT, 'weight': TEXT, 'on': TEXT, 'mw': OSTR}}     # mw: the thing's Chinese measure word
    setup = {'type': 'object', 'properties': {
        'en': STR, 'zh': STR, 'text': TEXT, 'facing': NUM, 'card': BOOL, 'card_own': BOOL, 'low': BOOL, 'high': BOOL,
        'near': TEXTS, 'far': BOOL, 'opening': TEXT, 'mirror': TEXT, 'landmark': TEXT, 'behind': TEXT,
        # 2.0.2: `glass: true` (as references/spec.md documents it) is the glass the set-up looks through, in plain words
        'glass': {'type': ['text', 'boolean', 'null'], 'true_text': {'en': 'the glass', 'zh': '玻璃'},
                  'doc': 'the glass the set-up looks through, in words, or `true` for "the glass"'},
        'behind_colour': TEXT, 'lower': TEXT, 'toward_key': BOOL, 'sees': {'type': ['array', 'object', 'string', 'null']},
        'faces': {'type': ['array', 'object', 'string', 'null']}, 'at': {'type': 'array', 'items': NUM}, 'key_rel': NUM}}
    XY = {'type': 'array', 'items': NUM, 'minItems': 2}
    mark = {'type': 'object', 'properties': {
        'at': D(XY, 'a point `[x, y]`'), 'line': D({'type': 'array', 'items': XY, 'minItems': 2}, 'a wall or a row `[[x, y], [x, y]]`'),
        'box': D({'type': 'array', 'items': XY, 'minItems': 2}, 'a table or a hut `[[x, y], [x, y]]`'),
        'en': D(STR, 'its name, written into the prompt'), 'zh': STR, 'exit': D(BOOL, '`true`: a way in or out'),
        'opening': D(BOOL, '`true`: an opening the frame may look through'), 'low': D(BOOL, '`true`: a low thing (a table, a parapet)'),
        'r': D(NUM, "a point's radius in metres")}}
    spot = {'type': 'object', 'properties': {'at': D(XY, 'where someone stands `[x, y]`'),
                                             'en': D(STR, 'the words WHERE and MOVE print'), 'zh': STR,
                                             'hide': D({'type': ['boolean', 'string', 'null']},
                                                       '`true` (or a mark key): a person here is half hidden behind that mark'),
                                             'exit': D(BOOL, '`true`: a way out (a move with `exit: true` to it leaves the place)')}}
    plan = {'type': 'object', 'properties': {
        'card_cam': D(XY, "where the card's camera stands, `[x, y]` (`[0, 0]`)"),
        'card_facing': D(NUM, "the card camera's look, degrees (`0`)"),
        'ceiling_m': D(NUM, "an interior's ceiling height in metres (the wide set-up stays 0.3 m under it)"),
        'marks': {'type': 'object', 'additionalProperties': mark}, 'spots': {'type': 'object', 'additionalProperties': spot}}}
    LG = L['light_gen']
    light = {'type': ['object', 'text', 'null'], 'properties': {
        'key': {'type': 'object', 'properties': {
            'type': {'enum': keys(LG['sources']) + [a for k in keys(LG['sources']) for a in LG['sources'][k].get('aliases') or []] + [None],
                     'soft': 'the place keeps the older light lines'}, 'what': TEXT, 'az': NUM,
            'el': {'enum': ['low', 'level', 'high', 'overhead', 'below', None]}, 'colour': TEXT, 'lands': TEXT,
            'toward': TEXT, 'place': TEXT}},
        'second': {'type': ['object', 'null'], 'properties': {'type': {'enum': keys(LG['seconds']) + [None],
                                                                       'soft': 'no second source is written'}, 'phrase': TEXT}},
        'bounce': {'type': ['array', 'null'], 'items': {'type': 'object', 'properties': {
            'what': TEXT, 'material': {'enum': list(LG['bounces']['carry']) + [None], 'soft': 'the default bounce colour'}}}},
        'glows': {'type': ['array', 'null'], 'items': {'type': ['object', 'text'], 'properties': {'what': TEXT, 'az': NUM}}},
        'air': {'type': ['object', 'null'], 'properties': {'kind': {'enum': keys(LG['air']['kinds']) + [None]}}},
        'through': TEXT, 'accent': {'type': ['object', 'null'], 'properties': {'what': TEXT, 'colour': TEXT, 'wide': BOOL}},
        'palette': TEXT, 'dark': TEXT}}
    place = {'type': 'object', 'properties': {
        'name': TEXT, 'card': OSTR, 'map': TEXT, 'landmarks': TEXTS, 'stage': TEXT, 'stage_near': TEXTS, 'open': BOOL,
        'setups': {'type': 'object', 'additionalProperties': setup}, 'light': light,
        'sun': {'type': ['object', 'null']}, 'hour': OSTR, 'cards': {'type': 'object', 'additionalProperties': {'type': 'object'}},
        'ground': TEXT, 'overhead': TEXT, 'lower': TEXT, 'glows': {'type': 'array', 'coerce': True}, 'sound': TEXT,
        'crowd': {'type': ['boolean', 'text', 'null']}, 'empty': BOOL, 'exterior': {'type': ['boolean', 'null']}, 'sky': TEXT,
        'palette': TEXT, 'accent': TEXT, 'era': TEXT, 'key': TEXT, 'accent_lock': TEXT, 'weather': weather,
        'openings': TEXTS, 'glass': TEXTS, 'mirrors': TEXTS, 'pass_line': TEXT, 'card_props': {'type': 'object'},
        'card_facing': NUM, 'plan': plan, 'ceiling': {'type': ['boolean', 'text', 'null']}, 'ceiling_m': NUM, 'crowd_count': {'type': 'integer', 'minimum': 1},
        'cold': {'type': ['boolean', 'null']},
        # 2.3.2: higgsfield-location-skill's plan (card_build.py --plan) writes these two into the place object
        'line_side': D(OSTR, 'a mark or spot key of the plan: read as `blocking.line_side` when the spec gives none'),
        'action_line': D({'type': ['object', 'text', 'null']}, "the card plan's line of action (`from`, `to`, its words): "
                         'a note; the engine draws the line between the two main people itself')}}
    # a card per hour: a place of its own (its own card, plan, set-ups, light), one level deep
    place['properties']['cards'] = {'type': 'object', 'additionalProperties': {'type': 'object', 'properties': dict(place['properties'])}}
    surface = {'type': 'object', 'properties': {'start_frame': BOOL, 'name': STR, 'cap': {'type': 'integer', 'minimum': 1}}}
    force = {'type': 'object', 'properties': {
        'angle': {'enum': keys(L['angles']) + keys(L['angles_forced']) + [None]}, 'move': {'type': ['text', 'null']},
        'size': {'enum': keys(L['sizes']) + [None]}, 'view': {'enum': keys(L['views']) + [None]},
        'height': {'enum': keys(L['heights']) + ['status', None]}, 'setup': OSTR, 'held_by': TEXT,
        'third': D(OSTR, '`left` or `right`; `centre` (or `center`): a centred, symmetrical frame, only on the user\'s '
                         'explicit request (reported as a NOTE); any other value is read as the computed third'),
        'still': BOOL, 'mode': {'enum': list(MODES)},
        'on': D(OSTR, '2.4.2: the @tag whose face the shot frames (its subject), at any size; the beat\'s own person is then '
                      'its partner. Default: the beat\'s own person; in a fight clip a blow at close or tight (the peak), '
                      'and at chest unless the shot before or after is on that face, frames the one it lands on. A tag '
                      'that is no person of the scene is a CHECK F-FORCE')}}
    say_item = {'type': ['text', 'array', 'object'], 'properties': {
        'line': TEXT, 'who': OSTR, 'how': TEXT, 't': NUM, 'at': NUM, 'vo': BOOL, 'over': OSTR,
        'gloss': D(TEXT, 'the line\'s meaning in the user\'s language, for subtitles at the edit; never printed in the '
                         'prompt: it goes to the shot list and to <id>.lines.srt')}}
    beat = {'type': 'object', 'properties': {
        'type': {'enum': keys(L['beats']) + ['status', None]}, 'who': OSTR, 'with': OSTR,
        't': {'type': 'number', 'minimum': 0.1, 'maximum': 60}, 'do': TEXT,
        'say': {'type': ['text', 'array', 'object', 'null'], 'items': say_item, 'properties': say_item['properties']},
        'say_t': NUM, 'how': TEXT, 'feel': TEXT, 'thing': {'type': ['text', 'null']}, 'force': force, 'force_split': force,
        'key': {'type': ['number', 'boolean', 'null']}, 'peak': BOOL, 'status': {'enum': ['power', 'humbled', None]},
        'end': TEXT, 'sfx': TEXT, 'target': TEXT, 'vo': BOOL, 'over': OSTR,
        'contact': {'type': ['object', 'null'], 'properties': {'t': NUM, 'on': OSTR, 'part': TEXT, 'cause': TEXT, 'end': TEXT,
                                                               'kind': OSTR, 'power': {'type': ['string', 'integer']}}},
        'contacts': {'type': 'integer', 'minimum': 1},
        'power': {'enum': list(L['v351']['pad']['power_rung']) + [0, 1, 2, 3, None]},
        'throw': {'type': 'object'}, 'hold': BOOL, 'cut': STR, 'roll': {'type': 'integer'}, 'roll_split': {'type': 'integer'},
        'reroll_avoid': {'type': 'array'}, 'reroll_avoid_split': {'type': 'array'},
        'props': {'type': 'object'}, 'state': {'type': ['object', 'string']}}}
    # the acting fields of a beat; a wrong type stops the build with its path
    # ("by": 5 printed "she 5"); `doc` feeds references/vocab.md
    beat['properties'].update({
        'to': D(OSTR, 'the @tag the beat is played toward (present in the beat)'),
        'wants': D(TEXT, 'the objective toward `to`, "to …"; printed in the cue when the beat has no `by`'),
        'against': D(TEXT, 'the obstacle; a note for the writer that the checks read (F-HIDE, F-LANG); never printed: '
                           'the act in `by` carries it'),
        'by': D(TEXT, 'one physical act aimed at `to`, starting "at Ns"'),
        'why': D(TEXT, 'its cause, printed in brackets after the act'),
        'leak': D({'type': ['text', 'object', 'null'], 'properties': {'who': OSTR, 'en': OSTR, 'zh': OSTR, 'text': TEXT,
                                                                        't': NUM}},
                  'the one visible, timed tell of a hidden feeling ("at 17s her thumb presses …"); `{"who": "@teo", "en": …, '
                  '"zh": …}` for someone other than the actor'),
        'turn': D({'type': ['object', 'null'], 'properties': {'t': NUM, 'cause': TEXT, 'by': TEXT}},
                  '`{"t": 16, "cause": "when he says \\"Friday\\"", "by": "steps in half a step"}`'),
        'lands': D(TEXT, 'the visible result in the partner'),
        'listens': D({'type': ['object', 'null'], 'properties': {'who': OSTR, 'wants': TEXT, 'by': TEXT}},
                     '`{"who": "@teo", "wants": "to …", "by": "his eyes stay on the ticket"}`: the listener\'s task during '
                     'the partner\'s line'),
        'face': D(TEXT, 'one held face ("his eyes steady on her, his mouth closed after the last word"), on the peak too'),
        'cross': D(BOOL, '`true`: the camera may cross the line in this beat (with a move through a threshold or a '
                         'visible arc)'),
        'acting_type': OSTR})
    beat['properties']['peak'] = D(BOOL, '`true`: this beat\'s act is the big one')
    far = {'type': 'object', 'required': ['who'], 'properties': {
        'who': STR, 'task': TEXT, 'size': {'type': 'number', 'minimum': 0, 'maximum': 100}, 'zone': OSTR,
        'shots': {'type': 'array', 'items': {'type': 'integer'}}, 'patch': TEXT}}
    # 2.3.2: a state row's look and place also as ["en", "zh"], the acting skill's compact form (read as {"en", "zh"})
    TEXT2 = dict(TEXT, pair_list=True)
    prop = {'type': 'object', 'properties': {
        'holder': OSTR, 'on': TEXT, 'scale': TEXT,
        'states': {'type': 'array', 'items': {'type': 'array', 'minItems': 3, 'prefixItems': [TEXT2, NUM, NUM, TEXT2]}}}}
    bible = {'type': 'object', 'properties': {
        'people': {'type': 'object', 'additionalProperties': person},
        'things': {'type': 'object', 'additionalProperties': thing},
        'places': {'type': 'object', 'additionalProperties': place},
        'style': TEXT, 'era': TEXT, 'locks': {'type': 'object'},
        'pairs': {'type': 'array', 'items': {'type': 'array', 'items': STR}},
        'elements': {'type': 'array', 'items': STR, 'coerce': True}, 'surface': surface, 'title': TEXT}}
    FACES = {'type': ['string', 'number', 'null']}
    WHERE_ = {'type': ['string', 'array', 'null']}
    POSE_ = {'enum': list(POSE_KEYS) + [None]}     # the posture START, END, the opener and WHERE say
    blocking = {'type': 'object', 'properties': {
        'start': D({'type': 'object', 'additionalProperties': {'type': ['object', 'string'], 'properties': {
            'at': WHERE_, 'faces': FACES, 'beyond': OSTR, 'pose': POSE_}}},
            '`{"@tag": {"at": …, "faces": …, "pose": …}}`: `at` a spot key, a mark key, `[x, y]`, or `"off"` (not in the place '
            'yet, with `beyond`: the exit mark they are behind); `faces` a spot or mark key, an @tag, `"camera"`, or degrees; '
            '`pose` sits, stands, crouches, kneels, lies or leans (START, END, the opener and WHERE say it). Default '
            "start: the previous part's end (`continues`), else the auto start; default facing: the beat's partner, else "
            'its thing, else 45 degrees toward the card camera'),
        'moves': D({'type': 'array', 'items': {'type': 'object', 'required': ['who'], 'properties': {
            'who': STR, 'to': WHERE_, 't0': NUM, 't1': {'type': ['number', 'null']}, 'enter': OSTR, 'exit': BOOL, 'pose': POSE_,
            'from': WHERE_, 'how': TEXT, 'faces': FACES, 'beat': {'type': 'integer', 'minimum': 0}}}},
            '`[{"who", "to", "t0", "t1", "enter", "exit", "from", "how", "faces"}]`: `to` a spot, a mark, an @tag or '
            '`[x, y]`; `t0`, `t1` seconds (`t1` defaults to a walk); `enter` the exit mark they come in through; `exit: '
            'true` they leave through the mark in `to`; `from` is checked against where they are; `how` in words ("quick '
            'steps", "runs"); `faces` the facing on arrival; `pose` the posture on arrival (sits, stands, crouches, kneels, '
            'lies, leans)'),
        'turns': D({'type': 'array', 'items': {'type': 'object', 'required': ['who'], 'properties': {
            'who': STR, 'faces': FACES, 't': NUM}}}, '`[{"who", "faces", "t"}]` (`faces` as in `start`)'),
        'line_side': D(OSTR, 'a mark or spot key: every view stays on the side of the line where that thing is'),
        'cross': D({'type': ['array', 'boolean'], 'items': {'type': 'integer', 'minimum': 0}},
                   'beat indices (0-based) where the camera may cross the line, with a move through a threshold or a '
                   'visible arc; or `cross: true` on the beat'),
        'opener': D({'type': ['boolean', 'object', 'null']}, '`true`: a 1 s service opener (a wide with everyone at their spot) is carved out of beat 1; off by default, so the first story shot starts at 0 s; every second in the spec is a clip second counted from 0')}}
    spec = {'type': 'object', 'properties': {
        'id': {'type': ['string', 'number']}, 'lang': {'enum': ['en', 'zh', None]}, 'aspect': STR, 'resolution': STR,
        'numbers': BOOL, 'binding': {'enum': ['tags', 'names', 'images', None]},
        'bible': {'type': ['string', 'object', 'null']}, 'place': {'type': ['string', 'object', 'null']},
        'place_state': OSTR, 'hour': OSTR,
        'cast': {'type': 'array', 'items': STR}, 'extras': {'type': 'array', 'items': STR}, 'far': {'type': 'array', 'items': far},
        'state': {'type': 'object', 'additionalProperties': STR}, 'costume': {'type': 'object', 'additionalProperties': STR},
        'people': {'type': 'object', 'additionalProperties': person}, 'things': {'type': 'object', 'additionalProperties': thing},
        'props': {'type': 'object', 'additionalProperties': prop}, 'sides': OSTR, 'seed': {'type': ['integer', 'number', 'string']},
        'regime': {'enum': ['handheld', 'smooth', 'static', None]}, 'register': {'enum': keys(L['registers']) + [None]},
        'genre': {'enum': keys(L['genres']) + [None]}, 'glass': {'enum': keys(L['glass']) + [None]}, 'weather': weather,
        'dur': {'type': ['number', 'null'], 'minimum': 1, 'maximum': 60}, 'role': {'enum': list(L['split']['roles']) + [None]},
        'hook': BOOL, 'min_shots': {'type': 'integer', 'minimum': 1}, 'inserts': BOOL, 'continues': OSTR, 'order': NUM,
        'end': TEXT, 'goal': TEXT, 'brief': TEXT, 'mode': {'enum': list(MODES) + [None]},
        'force': {'type': 'object', 'properties': {'mode': {'enum': list(MODES) + [None]},
                                                   'third': D(OSTR, '`centre` (or `center`): every shot centred and '
                                                                    'symmetrical (the service opener excepted), a pass '
                                                                    'brief keeps its centre words; only on the user\'s '
                                                                    'explicit request')}},
        'keep': {'type': 'array', 'items': STR, 'coerce': True},
        'rewrite': D({'enum': ['advise', 'fix']}, 'intent first: `advise` keeps your words and forced choices and lists '
                     'what the engine would have rewritten as ADVICE; `fix` rewrites as the shipped engine does'),
        'medium': D({'enum': ['drawn', 'photo']}, '`drawn` for a drawn or animated project (an animal keeps its '
                    'sheet\'s design); read from the style anchor when absent'),
        'want': D({'type': 'object', 'additionalProperties': TEXT}, 'what they want in this scene'),
        # 2.1.0: acting as a task (no feeling labels) and the place's own life around the scene
        'tasks': D({'type': 'object', 'additionalProperties': {'type': 'object', 'properties': {
            'wants': TEXT, 'against': TEXT, 'tactic': TEXT, 'hides': TEXT, 'eyes': TEXT, 'inner': TEXT}}},
            'per person: wants, what stands in the way (against), the way of getting it (tactic, a verb aimed at the '
            'partner), what stays hidden, a job for the eyes, one unsaid thought (inner); printed in place of `plays`'),
        'direction': D(TEXT, 'the scene direction everyone plays in silence ("the bell has rung; twenty minutes")'),
        'life': D({'type': 'array', 'items': {'type': 'object', 'properties': {
            'where': {'enum': ['near', 'mid', 'far', 'all', 'edge', None]}, 'who': TEXT, 'does': TEXT,
            'talks': {'type': ['boolean', 'null']}}}},
            '2-4 background mini-scenes by distance (near, mid, far, all, edge): who and what they do, each on their own '
            'task, out of step with the story and each other'),
        'life_dense': D({'type': ['boolean', 'null']}, '`true`: bodies fill the edges of the frame (a packed place)'),
        'sound': D(TEXT, '2.2.0: this clip\'s own live sound, in place of the place\'s `sound` ("the wind and the engines; '
                         'the only music is the piano")'),
        'geometry': D({'type': ['boolean', 'null']}, '2.3.0: `false` turns the frame geometry off (who is in each frame, '
                      'the face\'s third from the set-up\'s picture, the line across cuts, set-up variety); on by default'),
        'acting_style': D({'enum': ['tasks', 'paragraph', None]}, '2.3.0: `paragraph` (the default) writes each person\'s acting '
                          'as one plain paragraph (what they want now and what is at stake, how it moves through the clip, '
                          'the turn); `tasks` the task lines'),
        'camera_style': D({'enum': ['live_handheld', 'plan', 'poetic_handheld', None]}, '2.4.0: `live_handheld` (the default): '
                          'every shot handheld and alive, every motivated move kept (no budget), the other shots (insert, '
                          'point of view, wide, high, opener, held reaction) a live handheld move; a still frame only with '
                          '`force.still` / `force.move: "locked"`; `plan` the 2.3.2 moves (inserts, points of view, wides, the '
                          'opener and the held reaction locked); 2.3.0: `poetic_handheld`: every shot handheld, the '
                          'frame breathing and drifting toward light, hands and faces, the focus wandering between a face '
                          'and the near foreground'),
        'squeeze_ladder': D({'enum': ['camera_last', 'plan', None]}, '2.4.0: the order the writer tightens an over-long prompt in: '
                            '`camera_last` (the default) cuts repeated body mechanics and the blocking stops first and the '
                            'camera words last; `plan` the 2.3.2 order (also with `camera_style: "plan"`)'),
        'insert_move': D({'enum': ['hands', 'inserts', 'face', None]}, '2.4.1: where the handheld drift of an insert, a top-down detail '
                         'or a point of view goes: `hands` (the default) down to the hands and the thing they work, never '
                         'to a face (2.4.2: also an unmoved shot of hands at work); `inserts` the 2.4.1 rule (inserts only); '
                         '`face` the 2.4.0 / 2.3.2 words (a held reaction or a poetic drift in on the face, also on an insert)'),
        'fight_shots': D({'enum': ['live', '2.4.1', None]}, '2.4.2: `live` (the default): in a fight clip (`fight`, register or '
                         'genre action) a hit, confront or chase shot keeps its key event 1.0 s before its cut (the peak '
                         '1.5 s) and its look before the blow (`by`) 0.3 s after its cut; a blow at close or tight (and at '
                         'chest unless the shot before or after is on that face) frames the one it lands on; a spectacle '
                         'shot (a fall, a crash, a splash, no task) asks no task; `2.4.1` the 2.4.1 prompt and report'),
        'close_word': D({'enum': ['jinjing', 'texie', None]}, '2.4.3: the Chinese word of the size `close` on a face: `jinjing` '
                        '(近景, the default) or `texie` (特写; the fight skill 1.6.2 writes it). English is never changed'),
        'blow_swing': D({'enum': ['after', 'at', None]}, '2.4.3: `after` (the default): the handheld view swings with a blow '
                        '0.2 s after the contact, so the contact frame stays sharp; `at` the 2.4.2 words (at the contact second)'),
        'frame_words': D({'enum': ['full', 'plain', None]}, '2.4.0: `plain` (the default) prints no frame geometry (no face '
                         'third, no side, no held side), no stop, posture or turn at a second (a move with its own `how` '
                         'stays as a plain act), the hit mechanics once (the closing line) and no sun ahead in the classic '
                         'LIGHT line; `full` prints the 2.3.2 words'),
        'tics': {'type': ['boolean', 'array']}, 'refs': {'type': 'array', 'items': {'type': 'object'}}, 'to_lens': BOOL,
        'sees': {'type': 'object'}, 'fight': OSTR, 'beats': {'type': 'array', 'items': beat}, 'surface': surface,
        'elements': {'type': 'array', 'items': STR, 'coerce': True}, 'opener': {'type': ['boolean', 'object', 'null']}, 'blocking': blocking,
        'treatment': D({'type': ['object', 'null'], 'properties': {
            'intent': D(TEXT, 'what happens, in two or three plain sentences (the story paragraph opens on it)'),
            'stakes': D(TEXT, 'what is at stake, each person\'s want (else `want` and `hides` are printed)'),
            'subtext': D(TEXT, 'what is under the words'), 'key_image': D(TEXT, 'the one image to remember (else `end`)'),
            'peak': D(TEXT, 'the peak: the second and the act'), 'mood': TEXT, 'look': D(TEXT, 'the look (else the genre\'s film look)'),
            'blocking': D(TEXT, 'how the bodies use the space and how the distance changes (feeds `blocking`; not printed)'),
            'camera': D(TEXT, 'the camera idea (feeds `force`; not printed)'),
            'wants': {'type': ['object', 'null'], 'additionalProperties': TEXT}}},
            'the TREATMENT written before the spec: intent, stakes, subtext, wants, key_image, blocking, camera, '
            'peak, mood, look; intent, stakes, subtext, peak, mood, look and key_image print in the story paragraph'),
        'plays': D({'type': 'object', 'additionalProperties': TEXT}, 'the pair "with X over Y" for WHO PLAYS WHAT '
                                                                      '("with patience over hurt"), printed with the first act'),
        'cold': D({'type': ['boolean', 'null']}, '`true` or `false`: visible breath only in the cold (read from snow, frost '
                                                   'or winter words by default)'),
        'part': {'type': ['string', 'number', 'boolean', 'null']},
        'layout': {'enum': ['A', 'B', 'a', 'b', None]},
        'acting': D({'type': ['string', 'object']}, 'CineDance 1.2.1: the acting file (a path beside the spec) or object: '
                    'cinedance-acting\'s builder writes want, tasks, hides and each beat\'s acting fields from it (acting_pass.py); '
                    'acting written by hand in the spec stops the build (ERROR A-HAND)'),
        'cuts': D({'enum': ['authored', 'engine', None]}, 'CineDance 1.2: `authored` (the default): every cut is a beat '
                  'you wrote; the engine adds no shots and no cut quota. `engine`: the 2.4.0 live layout (density cuts, '
                  'a cut per 3 s, shot counts by role, sizes leaning close)'),
        'shot_layout': D({'enum': ['live', 'plan', None]}, '2.4.0: `plan` keeps the 2.3.2 shot layout (no density cuts, no '
                         'cut-per-3-s rule, no layout CHECKs); `live` (default) cuts to 1-2 events per shot, action shots '
                         'of 3 s or less, a cut per 3 s'),
        'hides': D({'type': 'object', 'additionalProperties': TEXT}, 'the fact they keep back, never a feeling (give it a `leak`); '
                   'CineDance 1.2.1: written by cinedance-acting\'s builder from `acting`')}}
    spec['properties']['bible'] = {'type': ['string', 'object', 'null'], 'object_schema': bible}
    spec['properties']['place'] = {'type': ['string', 'object', 'null'], 'object_schema': place}
    _SCHEMA = {'spec': spec, 'bible': bible}
    return _SCHEMA


# fields of a writer's own notes that are never warned about (and every field starting with "_")
SCHEMA_META = {'title', 'note', 'notes', 'comment', 'comments', 'about', 'source', 'status', 'doc'}
UNKNOWN_FIELD = 'an unknown field: the build reads nothing from it'

_TYPE_WORDS = {'string': 'text', 'number': 'a number', 'integer': 'a whole number', 'boolean': 'true or false', 'null': 'null',
               'object': 'an object', 'array': 'a list', 'text': 'text or {"en": ..., "zh": ...}', 'any': 'anything'}


def _is_type(v, t):
    if t == 'any':
        return True
    if t == 'string':
        return isinstance(v, str)
    if t == 'number':
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    if t == 'integer':
        return isinstance(v, int) and not isinstance(v, bool)
    if t == 'boolean':
        return isinstance(v, bool)
    if t == 'null':
        return v is None
    if t == 'object':
        return isinstance(v, dict)
    if t == 'array':
        return isinstance(v, list)
    if t == 'text':
        return isinstance(v, str) or (isinstance(v, dict) and bool(set(v) & {'en', 'zh'})
                                      and all(isinstance(v.get(k), (str, type(None))) for k in ('en', 'zh')))
    return False


def _got(v):
    s = json.dumps(v, ensure_ascii=False)
    return s if len(s) <= 40 else s[:39] + '…'


def schema_check(v, s, path, notes, errs):
    """Check v against the schema s; returns v, coerced where the schema allows it (notes get (path, what))."""
    if s.get('pair_list') and isinstance(v, list) and 1 <= len(v) <= 2 and all(isinstance(x, str) for x in v):
        # 2.3.2: a text as ["en", "zh"] (or ["en"]), as the acting skill's compact spec writes a prop state row's cells
        notes.append((path, 'a text given as ["en", "zh"] (the acting skill\'s compact form): read as {"en": …, "zh": …}'))
        return v[0] if len(v) == 1 else {'en': v[0], 'zh': v[1]}
    if 'enum' in s:
        if v not in s['enum']:
            if s.get('soft') and isinstance(v, str):
                # a value the engine reads with a fallback (an unknown light type keeps the older light lines, an
                # unknown material the default bounce): said, never a block
                notes.append((path, UNKNOWN_FIELD + ' as a value (%s): %s; the known values are %s' % (
                    _got(v), s.get('soft'), ', '.join(json.dumps(x) for x in s['enum'] if x is not None))))
            else:
                errs.append('%s: %s is not one of %s' % (path, _got(v), ', '.join(json.dumps(x) for x in s['enum'] if x is not None)))
        return v
    t = s.get('type', 'any')
    types = t if isinstance(t, list) else [t]
    if s.get('coerce') and 'array' in types and not isinstance(v, list) and v is not None and _is_type(v, 'text'):
        notes.append((path, 'one text where a list is expected: read as a list of one item'))
        v = [v]
    if not any(_is_type(v, x) for x in types):
        errs.append('%s must be %s (got %s)' % (path, ' or '.join(dict.fromkeys(_TYPE_WORDS[x] for x in types)), _got(v)))
        return v
    if isinstance(v, bool) and 'true_text' in s:
        return dict(s['true_text']) if v else None     # 2.0.2: a flag where words are printed reads as the words
    if _is_type(v, 'number'):
        if 'minimum' in s and v < s['minimum']:
            errs.append('%s must be %s or more (got %s)' % (path, s['minimum'], _got(v)))
        if 'maximum' in s and v > s['maximum']:
            errs.append('%s must be %s or less (got %s)' % (path, s['maximum'], _got(v)))
    plain_text = _is_type(v, 'text') and 'text' in types and not (set(v) - {'en', 'zh'})
    if isinstance(v, dict) and not (_is_type(v, 'text') and 'text' in types and 'object' not in types) and not plain_text:
        sub = s.get('object_schema') or s
        props = sub.get('properties') or {}
        addl = sub.get('additionalProperties', True)
        for k in sub.get('required') or []:
            if k not in v:
                errs.append('%s.%s is missing' % (path, k))
        for k in list(v.keys()):
            p = '%s.%s' % (path, k) if path else str(k)
            if k in props:
                v[k] = schema_check(v[k], props[k], p, notes, errs)
            elif isinstance(addl, dict):
                v[k] = schema_check(v[k], addl, p, notes, errs)
            elif props and not (str(k).startswith('_') or k in SCHEMA_META):
                # an unknown field is read by nothing; say so (a typo like "bye" lost the act)
                near = difflib.get_close_matches(str(k), [x for x in props if x not in ('en', 'zh')], n=1, cutoff=0.72)
                notes.append((p, UNKNOWN_FIELD + (' (did you mean "%s"?)' % near[0] if near else '')))
    if isinstance(v, list):
        if 'minItems' in s and len(v) < s['minItems']:
            errs.append('%s must have %d items or more (got %d)' % (path, s['minItems'], len(v)))
        pre = s.get('prefixItems') or []
        for i, x in enumerate(v):
            sch = pre[i] if i < len(pre) else s.get('items')
            if sch:
                v[i] = schema_check(x, sch, '%s[%d]' % (path, i), notes, errs)
    return v


_BIBLES = {}


def load_bible_checked(p):
    """(bible, notes, errors) of a bible file, checked and coerced once per file version."""
    try:
        key = (os.path.abspath(p), os.path.getmtime(p))
    except OSError as e:
        return None, [], ['the bible %s could not be read (%s)' % (p, e)]
    if key in _BIBLES:
        b, notes, errs = _BIBLES[key]
        return json.loads(json.dumps(b)), list(notes), list(errs)
    try:
        with open(p, encoding='utf-8-sig') as f:
            b = json.load(f)
    except (OSError, ValueError) as e:
        return None, [], ['the bible %s could not be read (%s)' % (p, e)]
    notes, errs = [], []
    if not isinstance(b, dict):
        errs.append('the bible %s is not a JSON object' % p)
    else:
        b = schema_check(b, schema40()['bible'], 'bible', notes, errs)
    _BIBLES[key] = (json.loads(json.dumps(b)), notes, errs)
    return b, notes, errs


ONE_ARM_RX = re.compile(r'stump|missing|amputat|one[- ]armed|lost (?:his|her|their|the) (?:left |right )?(?:arm|hand)|no (?:left |right )?(?:arm|hand)'
                        r'|without (?:a |the |his |her )?(?:left |right )?(?:arm|hand)|残肢|断臂|断手|独臂|没有(?:左|右)?(?:手|臂|胳膊)|失去', re.I)


def people_used(spec):
    used = []
    for k in ('cast', 'extras'):
        used += [x for x in spec.get(k) or [] if isinstance(x, str)]
    used += [f.get('who') for f in spec.get('far') or [] if isinstance(f, dict) and isinstance(f.get('who'), str)]
    for b in spec.get('beats') or []:
        if isinstance(b, dict):
            used += [b.get(k) for k in ('who', 'with') if isinstance(b.get(k), str)]
    used += list((spec.get('people') or {}).keys()) if isinstance(spec.get('people'), dict) else []
    return list(dict.fromkeys(used))


def semantic_check(spec, bible, errs, src_of):
    """Checks across fields: 4.0 B32, a bare `hand` needs an anatomy clause that names the missing limb."""
    people = {}
    for src in ((bible or {}).get('people'), spec.get('people')):
        if isinstance(src, dict):
            for k, v in src.items():
                if isinstance(v, dict):
                    people.setdefault(k, {}).update(v)
    for t in people_used(spec):
        P = people.get(t) or {}
        if P.get('hand') in ('left', 'right') and P.get('one_arm') is None:
            an = canon(P.get('anatomy')) + ' ' + T(P.get('anatomy'), 'zh')
            if not ONE_ARM_RX.search(an):
                errs.append('%s.people.%s.hand: "hand" made a person one-armed; for the one remaining hand write "one_arm": "%s" '
                            'with an anatomy line naming the missing limb, for the dominant hand write "handed": "%s"'
                            % (src_of(t), t, P['hand'], P['hand']))


def schema_check_spec(spec, base, bible_default=None):
    """the spec and its bible against the schema. Returns (errors, notes); coerces in place."""
    notes, errs = [], []
    schema = schema40()['spec']
    if spec.get('quick') is True:
        # Extend the local view only. The regular g40 schema and its cached objects stay intact.
        fields = schema['properties'].copy()
        fields.update({k: {'type': 'boolean'} for k in ('quick', 'cd_lens', 'drama', 'silent')})
        fields.update({'style_prefix': {'type': 'string'}, 'continuity': {'type': 'string'},
                       'end_at': {'type': 'number'}, 'delivery': {'type': 'object'}})
        item = fields['beats']['items']
        props = dict(item['properties'], composition={'type': 'string'}, light={'type': 'string'},
                     cut_on={'type': 'string'}, exchange={'type': 'object'}, source={'type': 'string'})
        fields['beats'] = dict(fields['beats'], items=dict(item, properties=props))
        schema = dict(schema, properties=fields)
    schema_check(spec, schema, '', notes, errs)
    bible = spec.get('bible') if spec.get('bible') is not None else bible_default
    bobj = None
    if isinstance(bible, dict):
        bobj = bible     # checked above as the spec's own bible
    elif isinstance(bible, str):
        p = bible if os.path.isabs(bible) else os.path.join(base, bible)
        if os.path.exists(p):
            bobj, bn, be = load_bible_checked(p)
            notes += bn
            errs += be

    def src_of(t):
        return 'spec' if t in (spec.get('people') or {}) and 'hand' in ((spec.get('people') or {}).get(t) or {}) else 'bible'
    semantic_check(spec, bobj, errs, src_of)
    return errs, notes


# 2.3.2 ERROR A-UNREAD: a field of the acting skill (higgsfield-acting-director-skill) where this engine reads nothing.
# Before, it was one more unknown field (CHECK F-SCHEMA) and its acting never reached the prompt: a `react` copied from
# that skill's compact spec dropped the reaction the scene was built around (the QUAY A/B, 21.11). The build stops and
# names the path this engine reads the same thing at (lib_acting.json `unread`); every other unknown field stays F-SCHEMA.
_PATH_PART = re.compile(r'([^.\[\]]+)|\[(\d+)\]')


def _path_value(root, path):
    """the value at a schema path ("beats[1].react", "people.@a.tell") inside root, else None."""
    cur = root
    for key, idx in _PATH_PART.findall(path or ''):
        if idx:
            cur = cur[int(idx)] if isinstance(cur, list) and int(idx) < len(cur) else None
        else:
            cur = cur.get(key) if isinstance(cur, dict) else None
        if cur is None:
            return None
    return cur


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _unread_second(v):
    """the second of a timed acting text: [t, en, zh], {"t": …}, or a text opening on "at Ns" / "N秒"; else None."""
    if isinstance(v, (list, tuple)) and v:
        if _num(v[0]):
            return float(v[0])
        if isinstance(v[0], str) and re.fullmatch(r'\s*\d+(?:\.\d+)?\s*', v[0]):
            return float(v[0])
        v = v[0]
    if isinstance(v, dict):
        if _num(v.get('t')):
            return float(v['t'])
        v = v.get('en') or v.get('zh') or v.get('text')
    if isinstance(v, str):
        m = re.match(r'\s*(?:at\s+)?(\d+(?:\.\d+)?)\s*(?:s\b|secs?\b|seconds?\b|秒)', v, re.I)
        if m:
            return float(m.group(1))
    return None


def _unread_beat_at(spec, sec):
    """the index of the beat whose seconds hold `sec` (the beats' `t` summed from 0), as acting_build.py places a tell."""
    t0 = 0.0
    for k, b in enumerate(spec.get('beats') or []):
        t = b.get('t') if isinstance(b, dict) else None
        if not _num(t):
            return None
        if t0 < sec <= t0 + t or (k == 0 and sec <= 0):
            return k
        t0 += t
    return None


def acting_unread(spec, path, bible=None):
    """2.3.2: (field, target, how) when `path`, an unknown field of the schema, is a field of the acting skill that this
    engine reads at another path (`target`; `how` names its form); None for any other unknown field (CHECK F-SCHEMA)."""
    U = AC.lib().get('unread') or {}
    in_bible = str(path).startswith('bible.')
    p = path[len('bible.'):] if in_bible else str(path)
    i = who = None
    j = ''
    m = re.match(r'^beats\[(\d+)\]\.say(\[\d+\])?\.([^.\[\]]+)$', p)
    m2 = re.match(r'^beats\[(\d+)\]\.(listens|turn)\.([^.\[\]]+)$', p)
    m3 = re.match(r'^beats\[(\d+)\]\.([^.\[\]]+)$', p)
    m4 = re.match(r'^(people|tasks)\.([^.\[\]]+)\.([^.\[\]]+)$', p)
    if m and not in_bible:
        ctx, i, j, field = 'say', int(m.group(1)), m.group(2) or '', m.group(3)
    elif m2 and not in_bible:
        ctx, i, field = m2.group(2), int(m2.group(1)), m2.group(3)
    elif m3 and not in_bible:
        ctx, i, field = 'beat', int(m3.group(1)), m3.group(2)
    elif m4 and (m4.group(1) == 'people' or not in_bible):
        ctx, who, field = ('person' if m4.group(1) == 'people' else 'task'), m4.group(2), m4.group(3)
    elif re.match(r'^[^.\[\]]+$', p):
        ctx, field = 'top', p
    else:
        return None
    table = dict(U.get(ctx) or {})
    if ctx == 'top' and in_bible:
        table.update(U.get('bible_top') or {})
    target = table.get(field)
    if not target:
        return None
    beats = spec.get('beats') if isinstance(spec.get('beats'), list) else []
    b = beats[i] if i is not None and i < len(beats) and isinstance(beats[i], dict) else {}
    if ctx == 'person' and field == 'task' and not isinstance(_path_value(bible if in_bible else spec, p), dict):
        return None         # a text `task` is a background person's work (busy line), read by this engine
    if ctx == 'top' and field == 'peak' and not isinstance(_path_value(bible if in_bible else spec, p), bool):
        return None         # a text `peak` at the top is the treatment's peak, not the acting skill's flag
    if ctx == 'say' and field == 'zh':
        item = _path_value(spec, 'beats[%d].say%s' % (i, j))
        if not (isinstance(item, dict) and any(k in item for k in ('act', 'colour', 'color', 'cause', 'shape'))):
            return None     # a line's own Chinese side, not the Chinese of a compact delivery
    if who is None and isinstance(b.get('who'), str) and b['who'].startswith('@'):
        who = b['who']
    H = U.get('how') or {}
    how = H.get('say', '') if ctx == 'say' else ''
    if target == '@react':
        # where acting_build.py --form a prints a reaction: the beat's own person with no `by` -> `by`; the partner with
        # no `lands` -> `lands`; else the beat's `leak` with its owner
        r = _path_value(spec, p) if ctx == 'beat' else None
        r = r if isinstance(r, dict) else {}
        rw = (r.get('who') if isinstance(r.get('who'), str) else None) or b.get('who')
        if ctx != 'beat':
            target = 'beats[N].by, .lands or .leak'
        elif rw == b.get('who') and 'by' not in b:
            target = 'beats[%d].by' % i
        elif rw is not None and rw == b.get('to') and rw != b.get('who') and 'lands' not in b:
            target = 'beats[%d].lands' % i
        else:
            target = 'beats[%d].leak' % i + (' {"who": "%s", …}' % rw if rw and rw != b.get('who') else '')
        how = H.get('react', '')
    elif target == '@tell':
        # the `leak` of the beat that holds the tell's second, with its owner when that beat is someone else's
        sec = _unread_second(_path_value(bible if in_bible else spec, p))
        k = _unread_beat_at(spec, sec) if sec is not None else None
        owner = who if ctx in ('person', 'task') else b.get('who')
        if k is None:
            target = 'beats[N].leak, the beat at its second'
        elif 'leak' in beats[k]:
            target = "a free beat's leak (beats[%d] holds one)" % k
        else:
            bk = beats[k]
            target = 'beats[%d].leak' % k + (' {"who": "%s", …}' % owner if owner and owner != bk.get('who') else '')
        how = H.get('tell', '')
    target = target.replace('{i}', str(i)).replace('{j}', j).replace('{who}', who or '<@tag>')
    if in_bible:
        target = "the spec's " + target
    return field, target, how


def unread_findings(sc):
    """2.3.2 ERROR A-UNREAD: one lint error per acting-skill field read by nothing (Scene.unread); the build stops
    (exit 3, <id>.blocked.prompt.txt) and the message names the path this engine reads it at."""
    out = []
    msg = (AC.lib().get('unread') or {}).get('msg') or '{path}: read by nothing; this engine reads it at {target}{how}'
    for path in getattr(sc, 'unread', None) or []:
        got = acting_unread(sc.spec, path, sc.bible)
        if not got:
            continue
        field, target, how = got
        out.append({'code': 'A-UNREAD', 'severity': 'error', 'shot': None,
                    'msg': msg.replace('{path}', path).replace('{target}', target).replace('{how}', how),
                    'hint': {'field': path, 'move_to': target, 'rule': 'A-UNREAD'}})
    return out


def cmd_schema(a):
    print(json.dumps(schema40(), ensure_ascii=False, indent=1))
    return 0


# ---------------------------------------------------------------- commands

def read_spec(path, bible_default=None):
    try:
        with open(path, encoding='utf-8-sig') as f:
            spec = json.load(f)
    except (OSError, ValueError) as e:
        return None, str(e)
    if not isinstance(spec, dict):
        return None, 'the spec is not a JSON object'
    if 'bible' not in spec and not spec.get('quick') and spec.get('mode') != 'pass':
        try:
            relative = AR.default_bible(os.path.dirname(os.path.abspath(path)))
        except AR.AssetError as e:
            return None, str(e)
        if relative:
            spec['bible'] = relative
    bad = check_spec(spec)
    if bad:
        return None, bad
    # the schema, with the field's path
    errs, notes = schema_check_spec(spec, os.path.dirname(os.path.abspath(path)), bible_default)
    if errs:
        return None, 'the input does not match the schema (python3 g40.py schema prints it): ' + '; '.join(errs[:12]) + \
            ('; … and %d more' % (len(errs) - 12) if len(errs) > 12 else '')
    spec['_schema_notes'] = notes
    spec['_spec_path'] = os.path.abspath(path)      # cd 1.2.5: the bundle is stamped with this file's md5
    return spec, None


def check_spec(spec):
    """Type checks that would otherwise crash the build; everything else has a default."""
    if 'beats' in spec and not isinstance(spec['beats'], list):
        return '"beats" must be a list of beats'
    if 'cast' in spec and not (isinstance(spec['cast'], list) and all(isinstance(c, str) for c in spec['cast'])):
        return '"cast" must be a list of tags'
    d = spec.get('dur')
    if d is not None and not (isinstance(d, (int, float)) and not isinstance(d, bool) and math.isfinite(d) and 1 <= d <= 60):
        return '"dur" must be a number of seconds between 1 and 60 (got %r)' % (d,)
    for i, b in enumerate(spec.get('beats') or []):
        if not isinstance(b, dict):
            return 'beat %d is not an object' % (i + 1)
        t = b.get('t')
        if t is not None and not (isinstance(t, (int, float)) and not isinstance(t, bool) and math.isfinite(t) and 0 < t <= 60):
            return 'beat %d: "t" must be a positive number of seconds (got %r)' % (i + 1, t)
        for k in ('do', 'feel', 'end', 'how', 'thing', 'target', 'sfx'):
            v = b.get(k)
            if v is not None and not isinstance(v, (str, dict)):
                return 'beat %d: "%s" must be text or {"en": ..., "zh": ...}' % (i + 1, k)
        v = b.get('say')
        if v is not None and not isinstance(v, (str, dict, list)):
            return 'beat %d: "say" must be a line, {"en": ..., "zh": ...} or a list of [who, line]' % (i + 1)
        if isinstance(v, list):
            for it in v:
                if not (isinstance(it, (str, dict)) or (isinstance(it, (list, tuple)) and len(it) >= 2 and isinstance(it[1], (str, dict)))):
                    return 'beat %d: each item of "say" is a line or [who, line]' % (i + 1)
    for k in ('want', 'props', 'state', 'costume', 'force'):
        if k in spec and not isinstance(spec[k], dict):
            return '"%s" must be an object' % k
    for k in ('end', 'goal', 'brief'):
        if spec.get(k) is not None and not isinstance(spec[k], (str, dict)):
            return '"%s" must be text or {"en": ..., "zh": ...}' % k
    return None


def carry_lookup(spec, out, base, lang=None):
    """(the end state of the part this spec continues, the folders searched). The part's own id first, then
    its language twin (<id>_<lang>)."""
    c = spec.get('continues')
    if not c:
        return None, []
    searched = []
    ids = [str(c)] + (['%s_%s' % (c, lang)] if lang else [])
    for d in (out, base, os.path.join(base, 'out')):
        if not d or d in searched:
            continue
        searched.append(d)
        for cid in ids:
            res, v = load_prev(d, cid)
            if res:
                return res.get('end_state'), searched
    return None, searched


def carry_for(spec, out, base):
    return carry_lookup(spec, out, base)[0]


def rel_path(p, base):
    """a folder named relative to the spec's folder, so a report or a CHECK is the same on every machine."""
    try:
        return os.path.relpath(p, base)
    except ValueError:
        return p


def build_one(spec, base, lang=None, out=None, fresh=False, carry=None, dry=False, quiet=False, show_only=False, project=None):
    t0 = time.perf_counter()
    project = project or AR.locate(base)
    if project:
        project.validate_cast(spec)
        spec = dict(spec)
        bible = str(project.root / 'bible.json')
        if not spec.get('quick') and spec.get('mode') != 'pass':
            spec.setdefault('bible', os.path.relpath(bible, base))
        if 'bible' in spec:
            if not isinstance(spec['bible'], str) or os.path.realpath(os.path.join(base, spec['bible'])) != bible:
                raise AR.AssetError('this scene belongs to a different Bible')
        spec['_registry'] = [t for t in project.records if project.active(t)]
        if spec.get('quick'):
            spec['_project_order'] = [t for t in project.bible.get('people', {}) if t in spec.get('people', {})]
    # CineDance 1.2.1: the acting always goes through cinedance-acting's builder (acting_pass.py); its FIXes stop the build
    spec, act_errs, act_notes = AP.run(spec, base, lang or spec.get('lang') or default_lang(), rewrite_mode(spec))
    act_advice = list(getattr(AP, 'ADVICE', None) or [])
    sid = str(spec.get('id') or 'scene')
    if lang:
        sid_lang = sid if (lang == (spec.get('lang') or default_lang())) else sid + '_' + lang
    else:
        sid_lang = sid
    prev, pv = load_prev(out, sid_lang) if out else (None, 0)
    searched = []
    if carry is None:
        carry, searched = carry_lookup(spec, out, base, lang=lang)
    spec2 = dict(spec)
    spec2['_file_id'] = sid_lang   # the files carry the language; the seed keeps the spec's own id
    sc = resolve(spec2, base, lang=lang, out=out, carry=carry, fresh=fresh, prev=prev)
    join_ck = None
    if spec.get('continues') and not carry:
        # an unresolved continues is a CHECK naming the folders searched
        join_ck = ('join', 'F-JOIN', 'continues "%s", but no built part of that id was found in %s; build it into one '
                   'of these folders first (or give --out), or remove "continues"; this clip is joined as a clean cut'
                   % (spec['continues'], ', '.join(rel_path(x, base) for x in searched) or 'the output folder'))
        sc.checks.append(join_ck)
    text, blocks, attach = render(sc)
    sc.attach = attach
    if sc.mode == 'scene':
        sc, text, blocks, attach = lint_loop(sc, spec2, base, lang, out, carry, fresh, prev, text, blocks, attach)
        if join_ck and join_ck not in sc.checks:
            sc.checks.append(join_ck)     # a re-solved scene keeps the join CHECK (it was lost with the first scene)
    if spec2.get('quick') is True and (sc.mode != 'scene' or writer_mode(spec2) != 'v2' or not sc.beats):
        raise ValueError('Quick requires scene mode, beats and writer v2')
    if sc.mode == 'scene' and writer_mode(spec2) == 'v2' and sc.beats:
        try:
            text, blocks = writer_v2(sc, attach)
        except Exception as e:      # an engine fault of the writer: the block form is delivered, and the report says so
            if spec2.get('quick') is True:
                raise
            sc.checks.append(('prompt', 'F-WRITER', 'the five-part writer stopped (%s: %s); this build carries the block '
                              'form instead: tell the user it is an engine fault and give them the spec and the report'
                              % (type(e).__name__, e)))
    if project and sc.mode == 'scene':
        text, blocks = project.bind_text(sc.spec, {t[0] for t in attach}, text, blocks)
    budget_check(sc, text)           # 2.0.2: F-BUDGET for every layout (the classic writer and face mode too)
    method_check(sc, text)           # 2.3.0: F-METHOD in the paragraph acting mode
    place_thing_check(sc, text)      # 2.3.2: F-PLACE-THING, a place named after a thing, every mode
    window_setup_check(sc)           # 2.3.2: C-WINDOW, a set-up at a window reads as outside
    peak_thing_check(sc)             # 2.3.2: B-PEAK-THING, the peak's thing of the place out of its frame
    for f in (stranger_findings(sc) if sc.mode == 'scene' else []):
        if f not in sc.checks:
            sc.checks.append(f)
    sc.asset_snapshot = project.snapshot(t[0] for t in attach) if project else None
    assets_attached(sc, attach)      # the inventory against what the prompt attaches
    unread = unread_findings(sc) + act_errs     # 2.3.2: ERROR A-UNREAD; 1.2.1: A-HAND, A-BUILD
    sc.tips = list(sc.tips or []) + list(act_notes or [])
    sc.advice = list(getattr(sc, 'advice', None) or []) + [a for a in act_advice if a not in (getattr(sc, 'advice', None) or [])]
    if unread:
        sc.lint_errors = list(sc.lint_errors or []) + unread
        sc.lint_findings = list(sc.lint_findings or []) + unread
    sc.text = text
    version, wrote = (0, False)
    if not show_only:
        if sc.lint_errors:
            version, wrote = write_blocked(sc, text, blocks, attach, out, dry=dry)
        else:
            version, wrote = write_bundle(sc, text, blocks, attach, out, dry=dry)
    t = time.perf_counter() - t0
    if not quiet:
        report(sc, text, blocks, wrote, version, out, t, prev_res=prev if wrote else None, show_only=show_only)
    sc.text, sc.blocks, sc.attach, sc.elapsed, sc.version, sc.wrote = text, blocks, attach, t, version, wrote
    return sc


def budget_check(sc, text):
    """2.0.2: a prompt over the reading window is a CHECK F-BUDGET in every layout; the five-part writer reports its own
    (writer.budget_findings), the classic block form and face mode are measured here on the text delivered."""
    if any(len(c) > 1 and c[1] == 'F-BUDGET' for c in sc.checks):
        return
    bud = WR.CD.budget(sc, int(WR.lib().get('budget', 2000)))
    if bud is None:
        return
    tok = int(round(est_tokens(text or '')))
    if tok > bud:
        sc.checks.append(('prompt', 'F-BUDGET', 'the prompt is about %d est. tokens, over the %d the model reads closely; '
                          'split the clip into two generations (continues) or give fewer beats' % (tok, bud)))


LINT_PASSES = 3
LEFT_FIX = ' (a fix the build loop could not apply)'


def writer_v2(sc, attach):
    """2.0: the planner's resolved shots -> the five-part prompt (writer.py). The plan was linted on the engine's
    full block form (the B-, C- and F- findings stand); the L- findings read that block text, which is not delivered, so
    they are dropped, and the written prompt gets its own checks (F-INTENT, F-FORM, F-BUDGET)."""
    text, blocks = WR.write(sc, attach)
    sc.classic_text = getattr(sc, 'text', None)
    keep = []
    for c in sc.checks:
        code = c[1] if len(c) > 1 else ''
        if isinstance(code, str) and re.match(r'L\d', code) and str(c[0]).startswith(('shot', 'lint', 'HEAD')):
            continue
        keep.append(c)
    sc.checks = keep
    sc.lint_findings = [f for f in (sc.lint_findings or []) if not re.match(r'L\d', str(f.get('code')))]
    sc.lint_errors = [f for f in (sc.lint_errors or []) if not re.match(r'L\d', str(f.get('code')))]
    sc.tips = [t for t in sc.tips if not str(t).startswith('L33 ')]
    for f in WR.intent_findings(sc, text) + WR.form_findings(sc, text, blocks) + WR.drawable_findings(sc, text) + WR.acting_findings(sc, text) + WR.squeeze_findings(sc) + WR.budget_findings(sc):
        if f not in sc.checks:
            sc.checks.append(f)
    try:        # CineDance 1.2.0: the style anchor, the weak position words, the line timing
        for f in WR.CD.findings(sc):
            if f not in sc.checks:
                sc.checks.append(f)
        st, where = WR.CD.style_source(sc)
        if st:
            bud = WR.CD.budget(sc, int(WR.lib().get('budget', 2000)))
            st_tok = int(round(est_tokens(WR.CD.style_block(sc))))
            if bud is not None:
                sc.tips.append('CD-STYLE: the style anchor comes from %s and takes ~%d of the %d tokens'
                               % (where, st_tok, bud))
            else:
                sc.tips.append('CD-STYLE: the style anchor comes from %s and takes ~%d tokens (no token cap)'
                               % (where, st_tok))
    except Exception as e:
        sc.tips.append('CD: the CineDance checks stopped (%s); the prompt is unaffected' % e)
    wi = getattr(sc, 'writer_info', None) or {}
    sc.head_info = {'layout': 'v2', 'head_tokens': wi.get('tokens'), 'compact_rows': False, 'last_row_end': len(text),
                    'last_row_tokens': wi.get('tokens'), 'level': wi.get('level')}
    return text, blocks


def _leaves(node, out):
    """Every string leaf of a spec or bible (both languages of a {en, zh} text)."""
    if isinstance(node, dict):
        for v in node.values():
            _leaves(v, out)
    elif isinstance(node, list):
        for v in node:
            _leaves(v, out)
    elif isinstance(node, str) and node.strip():
        out.append(node)
    return out


def writer_words(sc):
    """the writer's own words as the built prompt prints them, for the lint hook. A Chinese
    text is printed after the rare-word swaps (敞开 -> 打开), so its swapped form is the writer's text too; and the
    writer's strings that contain a plan mark's name (a glow "the pale wall and the corridor door" / 浅色的墙和走廊门, a
    set-up's landmark) are found whole, in both languages, whatever the template glues to them (EN puts a comma after a
    copied phrase, ZH glues the next verb on). Returns (raw text, [writer strings that hold a mark name], [mark names]).
    Cached per scene."""
    if getattr(sc, '_writer_words', None) is not None:
        return sc._writer_words
    leaves = _leaves(sc.spec, []) + _leaves(sc.bible, [])
    if 'zh_swap_any' not in RX:
        RX['zh_swap_any'] = re.compile('[%s]' % re.escape(''.join(lib()['zh_swaps']) or '\x00'))
    more = []
    for x in leaves:
        if RX['zh_swap_any'].search(x) or (RX.get('zh_words') and RX['zh_words'].search(x)):
            y = ''.join(zh_swap_parts(x)[0])
            if y != x:
                more.append(y)
    more += printed_writer_forms(sc, leaves)     # the writer's words as the words passes print them
    raw = '\n'.join(leaves + more).lower()
    marks = set()
    if sc.blk:
        for m in sc.blk.marks.values():
            for lg in ('en', 'zh'):
                nm = m.get(lg)
                if isinstance(nm, str) and len(nm) >= 2:
                    marks.add(nm)
                    if lg == 'zh':
                        marks.add(''.join(zh_swap_parts(nm)[0]))
    held = sorted({x for x in leaves + more if x not in marks and len(x) <= 400 and any(m in x for m in marks)},
                  key=len, reverse=True)
    sc._writer_words = (raw, held, sorted(marks, key=len, reverse=True))
    return sc._writer_words


def _strs(o):
    """Every string inside a JSON-like value."""
    if isinstance(o, str):
        return [o]
    if isinstance(o, dict):
        return [x for v in o.values() for x in _strs(v)]
    if isinstance(o, list):
        return [x for v in o for x in _strs(v)]
    return []


def printed_writer_forms(sc, leaves=None):
    """the writer's strings as the prompt prints them after the words passes: the scene's F-NEG copies
    (place, people, things, props) and the F-DRAW / F-POS form of every string that holds a trigger word. The lint hook
    treats these as the writer's own words, as it does the bible's. Cached per scene."""
    got = getattr(sc, '_printed_writer', None)
    if got is not None:
        return got
    out = []

    def walk(o):
        if isinstance(o, str):
            out.append(o)
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    for o in (sc.place, sc.people, sc.things, sc.props):
        walk(o)
    trigs = tuple({t for r in _draw_rows() for t in r.trig})
    forms = [draw_text(sc, x) for x in out + list(leaves or []) if any(t in x.lower() for t in trigs)]
    sc._printed_writer = [x for x in out + forms if x]
    return sc._printed_writer


def lint_hook(sc):
    """The blocking module's B-codes over resolved v2 (the frame's own subject and partner, the shot's sub-blocks without
    the WHERE clause, which is the plan's own words); shots 1-based like the L-codes."""
    raw, held_words, mark_names = writer_words(sc)
    mark_low = {m.lower() for m in mark_names}

    def hook(text, blocks, R, lang):
        if not sc.blk:
            return []
        shots = []
        for d in R.get('shots') or []:
            sh = dict(d)
            sh['who'] = d.get('frame_who', d.get('who'))
            sh['to'] = d.get('frame_to', d.get('to'))
            b = sc.beats[d['i']] if isinstance(d.get('i'), int) and d['i'] < len(sc.beats) else None
            sh['speak_t'] = speak_times(sc, b) if b is not None else None     # the shot's sample second
            if d.get('angle_class') == 'pov':
                # a POV: the viewer is the beat's person, the partner is the person looked at (if any); the third on
                # screen is the looked-at person's, not the viewer's
                pt = (b.get('pov') if b is not None else None) or (None, None)
                sh['to'] = pt[1] if pt[0] == 'person' else None
                sh['third'] = None
            if d.get('held_by_kind') == 'fg':
                sh['held_by'] = None    # the set-up's own foreground (a door frame at the lens) stands at the lens by design
            bl = dict(d.get('blocks') or {})
            if 'FRAME' in bl:
                parts_w = re.split(r';? ?WHERE[:：]', bl['FRAME'], maxsplit=1)
                sh['where'] = parts_w[1] if len(parts_w) > 1 else ''     # B-OPENER reads who the opener names
                bl['FRAME'] = parts_w[0]
                if lang == 'zh':
                    # a raw key is printed as its Chinese label; the blocking checks read it as the key again
                    for lab_, key_ in sorted(((sc.label(k_), k_) for k_ in sc.people if isinstance(k_, str) and not k_.startswith('@')
                                              and RAW_KEY.fullmatch(k_) and RX['han'].search(sc.label(k_) or '')),
                                             key=lambda x: -len(x[0])):
                        sh['where'] = sh['where'].replace(lab_, key_)
            if isinstance(bl.get('LIGHT'), str):
                # the LIGHT line's first part places the source itself (beyond an edge, below, behind the lens): it
                # names a source, not a thing the frame shows
                bl['LIGHT'] = re.sub(r'^(LIGHT — )[^;；]*[;；]', r'\1', bl['LIGHT'])
                # the key source named again later in the line (its doubling in a puddle, its halo) is the light's
                # origin, not a claim that the source itself is in the field
                kw_ = light_key_names(sc)
                for nm in kw_:
                    bl['LIGHT'] = bl['LIGHT'].replace(nm, ' ')
            # the beat's own words quoted in CAMERA or FRAME ("at 2s, as the street door bangs open behind him") are
            # the action, not a view of the place: B-VIEW reads only the engine's own words
            # the writer's own place words (a bible light or background sentence, "lights the lane ahead") are the
            # writer's, as in ACTION: a clause of a checked sub-block found word for word in the spec or bible is not
            # the engine naming a mark it cannot see
            su = sc.blk.setups.get(d.get('setup')) or {}
            own = [x for x in (su.get('en'), su.get('zh'), sc.blk.setup_words(d.get('setup')) if su else None) if x]
            # the set-up's Chinese words as printed, after the rare-word swaps (敞开 -> 打开)
            own += [y for y in (''.join(zh_swap_parts(x)[0]) for x in own if RX['han'].search(x)) if y not in own]
            # the set-up's own near foreground (a bunk end, a door frame at the lens) stands at the lens by design
            for it in (sc.setups.get(d.get('setup')) or {}).get('near') or []:
                own += [x for x in ((it.get('en'), it.get('zh')) if isinstance(it, dict) else (it,)) if isinstance(x, str) and x]
            # the set-up's own words for what stands behind a face seen from it and its landmark are the
            # set-up's words too (DECISIONS #20), in both languages: an EN `behind` written as a paraphrase ("the street
            # window with its pink neon") never matched the mark, its ZH form (亮着粉色霓虹的临街窗) is the mark's name
            for k_ in ('behind', 'landmark'):
                v_ = (sc.setups.get(d.get('setup')) or {}).get(k_)
                for x in ((v_.get('en'), v_.get('zh')) if isinstance(v_, dict) else (v_,)):
                    if isinstance(x, str) and len(x) >= 2:
                        own.append(x)
                        if RX['han'].search(x):
                            own.append(''.join(zh_swap_parts(x)[0]))
            if b is not None and isinstance(b.get('fg'), str) and b.fg:
                own.append(b.fg)
            if b is not None and isinstance(b.get('toward'), str) and '@' not in b.toward and \
                    len(b.toward) >= (2 if RX['han'].search(b.toward) else 6):
                # where a face is turned is a direction, not a claim that it is in the field (4.0.2: the length
                # floor scaled to the language, 挡风玻璃 is four characters)
                own.append(b.toward)
            for kk in list(bl):
                if kk != 'ACTION' and isinstance(bl[kk], str):
                    for o in own:
                        bl[kk] = bl[kk].replace(o, ' ')
                    # the writer's whole strings that hold a mark name, in either language's form
                    for w_ in held_words:
                        if w_ in bl[kk]:
                            bl[kk] = bl[kk].replace(w_, ' ')
                    # the Chinese list comma 、 ends a clause as the English comma does
                    parts = re.split(r'((?<!\d)[.](?!\d)|[,;:，；。：、])', bl[kk])
                    # a clause that is a mark's bare name (a glow listed by its name) is the writer's list in both
                    # languages, whatever its length
                    bl[kk] = ''.join(' ' if (j % 2 == 0 and ((len(x.strip()) >= (5 if RX['han'].search(x) else 12)
                                                              and x.strip().lower() in raw) or x.strip().lower() in mark_low))
                                     else x for j, x in enumerate(parts))
            dtx = ' '.join(v for v in (d.get('do_final') or {}).values() if isinstance(v, str))
            for cl in re.split(r'(?<!\d)[.](?!\d)|[,;，；。]', dtx):
                cl = re.sub(r'^(?:(?:and|then)\s+)?(?:at \d+(?:\.\d+)?\s?s\b,?\s*|\d+(?:\.\d+)?秒时?，?)', '', cl.strip()).strip()
                if len(cl) >= 10:
                    for kk in list(bl):
                        if kk != 'ACTION' and isinstance(bl[kk], str):
                            bl[kk] = bl[kk].replace(cl, ' ')
            sh['blocks'] = bl
            shots.append(sh)
        out = field_findings(sc, R)
        # B-SPEAKER, a shot that holds a line sees its speaker (front, three-quarter or profile, inside the
        # frame), unless the spec plays the line over its listener; an error when some set-up on the camera side could,
        # a QUESTION when the plan has none
        for b in sc.beats:
            if b.angle in ('pov', 'opener') or b.setup not in sc.blk.setups:
                continue
            req = req_speakers(sc, b)
            if not req:
                continue
            fw = b.get('fwho') or b.who
            bad = [x for x in req if x in sc.blk.tags and sc.blk.sees(b.setup, x, speaker_t(sc, b, x)) not in ('front', 'three_quarter', 'profile')]
            bad += [x for x in req if x != fw and x in sc.blk.tags and x not in bad and
                    sc.blk.out_of_frame(b.setup, fw, [x], speaker_t(sc, b, x), shot_hfov(sc, b), b.get('fnear') or b['with'])]
            if not bad:
                continue
            bd = blk_shot(sc, b)
            can = [k for k in sc.setup_keys if k in sc.blk.setups and sc.blk.eligible(bd, k)[0] and speakers_seen(sc, b, k, req)]
            # 1.3.0: a synthesized wide-only set-up (W) is no remedy for a shot that is not a wide; with only such a
            # set-up left, the finding is advice for the writer, not an error the build loop cannot clear
            if b.size not in ('wide', 'full'):
                can = [k for k in can if (getattr(sc.blk, 'synth', {}) or {}).get(k) != 'wide']
            sev = 'error' if (can and not (b.force or {}).get('setup')) else 'question'
            out.append({'code': 'B-SPEAKER', 'severity': sev, 'shot': b.i + 1,
                        'msg': 'shot %d: %s speak%s seen from behind or out of the frame from set-up %s%s' % (
                            b.i + 1, ', '.join(bad), 's' if len(bad) == 1 else '', b.setup,
                            ('; set-up %s sees them' % ', '.join(can)) if can else
                            '; no set-up on the camera side sees them: add a set-up, a turn, or `over` on the line'),
                        'hint': {'exclude_setup': b.setup, 'field': 'place.setups / blocking.turns / say.over'}})
        # B-CARDVIEW, a wide (full, wide, two in depth, a medium with three or more people) from a
        # set-up that breaks the wide rule repeats the card picture or turns its order round
        for b in sc.beats:
            if b.setup not in sc.blk.setups or not b.get('_wide'):
                continue
            ok_w, why_w = sc.blk.wide_ok(b.setup, blk_shot(sc, b), first=first_wide(sc, b), view=b.view)
            if not ok_w:
                out.append({'code': 'B-CARDVIEW', 'severity': 'error', 'shot': b.i + 1,
                            'msg': 'shot %d: a %s %s from set-up %s breaks the wide rule (%s): it would repeat the card '
                                   'picture or its order' % (b.i + 1, b.angle, b.size, b.setup, '; '.join(why_w)),
                            'hint': {'exclude_setup': b.setup, 'field': 'beats[%d].force (size, setup)' % (b.src if isinstance(b.src, int) else b.i)}})
        out += setup_use_fixes(sc)
        # B-SIDES, every left/right word of a shot agrees with the order at the shot's one sample
        # second: the over-the-shoulder mass (and its shoulder) on the near person's side, the subject's third, the
        # LINE's order unless the sentence names the shot
        ANG3 = dict(lib()['angles'], **lib()['angles_forced'])
        for b in sc.beats:
            if b.setup not in sc.blk.setups or b.angle in ('pov', 'opener'):
                continue
            A3 = ANG3.get(b.angle) or {}
            bad3 = []
            fn3 = b.get('fnear')
            if A3.get('class') == 'shoulder' and fn3 in sc.blk.tags:
                sd = screen_side(sc, b, fn3)
                if sd and sd != b.mass:
                    bad3.append('%s\'s shoulder is on the %s, the frame puts it on the %s' % (fn3, sd, b.mass))
                if b.nside != b.mass:
                    bad3.append('the shoulder named (%s) is not the one at the %s edge' % (b.nside, b.mass))
            fw3 = b.get('fwho') or b.who
            if fw3 in sc.blk.tags and b.third in ('left', 'right') and not b.force.get('third'):
                bd3 = blk_shot(sc, b)
                tw3 = sc.blk.third(b.setup, fw3, sc.blk.where_t(fw3, bd3), b.get('fnear') if b.get('fnear') in sc.blk.tags else None)
                if tw3 and tw3 != b.third and A3.get('class') != 'pov' and natural_third(sc, b, fw3, A3) != b.third:
                    bad3.append('%s on the %s third, the order puts %s on the %s' % (fw3, b.third, fw3, tw3))
            if sc.blk.main and (b.i + 1) not in (getattr(sc.blk, 'line_except', None) or []) and \
                    sc.blk.line_inverted(b.setup, where_inputs(sc, b, A3)[0], shot_hfov(sc, b)):
                bad3.append('the LINE order is the other way round from set-up %s' % b.setup)
            if bad3:
                out.append({'code': 'B-SIDES', 'severity': 'error', 'shot': b.i + 1,
                            'msg': 'shot %d: %s' % (b.i + 1, '; '.join(bad3)),
                            'hint': {'exclude_setup': b.setup, 'field': 'engine: screen sides'}})
        if R6.speech() or R6.camera():
            out += R6.lint_findings(sc, text, R)     # lint list + §A.5 timing: CHECK advice, never an error
        for f in sc.blk.lint(shots):
            f = dict(f)
            n = f.get('shot')
            if isinstance(n, int):
                b = sc.beats[n] if n < len(sc.beats) else None
                h = f.get('hint') or {}
                if b is not None and f['code'] in ('B-ANGLE', 'B-SEES') and f['severity'] == 'error' and \
                        (h.get('exclude_angle') or h.get('angle')) in ('profile', 'lost_profile', 'three_quarter', 'deep_34', 'ots', 'frontal') \
                        and hand_sees(sc, b.setup, b.get('fwho') or b.who) is not None:
                    # a written `sees` of the set-up is the writer's override (stage 2): a NOTE, as in geo_ok
                    f['severity'] = 'note'
                # a POV of a thing has no partner: not an angle error
                if b is not None and f['code'] == 'B-ANGLE' and (f.get('hint') or {}).get('exclude_angle') == 'pov' \
                        and (b.get('pov') or (None,))[0] != 'person':
                    continue
                f['shot'] = n + 1
            out.append(f)
        return out
    return hook


WHERE_OUT = re.compile(r'out of frame|在画外|画外')
CUE_IN = {'en': [re.compile(r'(@[A-Za-z0-9_]+) plays to @'), re.compile(r'(@[A-Za-z0-9_]+) aims this at @'),
                 re.compile(r'(@[A-Za-z0-9_]+) — [^.\n]*the change lands')],
          'zh': [re.compile(r'(@[A-Za-z0-9_]+) ?(?:就这样)?对着 ?@[A-Za-z0-9_]+ ?演'), re.compile(r'(@[A-Za-z0-9_]+) — [^。\n]*变化落在')]}
FIELD_CLASSES = ('face', 'profile', 'back', 'shoulder', 'depth', 'two', 'side', 'low', 'high', 'through', 'mirror')


def where_out(where):
    """The tags a WHERE clause puts out of frame (the plan's words: "@teo by the dryers, out of frame beyond the left
    edge" / "@teo在烘干机旁，在画外，左边框之外")."""
    out = set()
    for cl in re.split(r'[;；]', where or ''):
        cl = re.split(r' — |——', cl)[-1] if (' — ' in cl or '——' in cl) else cl
        m = re.match(r'\s*(@[A-Za-z0-9_]+)', cl)
        if m and WHERE_OUT.search(cl):
            out.add(m.group(1))
    return out


def field_findings(sc, R):
    """the lint that sees the field. One shot, one answer on who is in the frame: the
    frame's own subject, the angle's partner (an over-the-shoulder shoulder, the near one of two in depth, a two-shot),
    a person who holds the other side (held_by), and a person the acting cue plays or a listener cue names, against the
    WHERE clause that puts them out of frame. A `fix` (B-FIELD): the subject's and the partner's re-solve the shot
    (another angle or set-up, applied by the loop: the WHERE and the angle are the plan's, the same in both languages);
    a cue on someone out of frame is a CHECK naming the beat."""
    out = []
    for d in R.get('shots') or []:
        bl = d.get('blocks') or {}
        fr = bl.get('FRAME') if isinstance(bl.get('FRAME'), str) else ''
        parts = re.split(r'WHERE[:：]', fr, maxsplit=1)
        if len(parts) < 2:
            continue
        gone = where_out(parts[1])
        if not gone:
            continue
        n = d.get('n')
        b = sc.beats[d['i']] if isinstance(d.get('i'), int) and d['i'] < len(sc.beats) else None
        if b is None or d.get('angle') == 'opener':
            continue    # the 0.5 s opener is B-OPENER's: its set-up is the opener's own
        claims = {}
        cls = d.get('angle_class')
        fw, ft = d.get('frame_who') or d.get('who'), d.get('frame_to') or d.get('to')
        if cls in FIELD_CLASSES and isinstance(fw, str):
            claims.setdefault(fw, []).append(('subject', {'exclude_setup': d.get('setup')}))
        if cls in ('shoulder', 'depth', 'two') and isinstance(ft, str):
            claims.setdefault(ft, []).append(('partner', {'exclude_angle': d.get('angle')}))
        if d.get('held_by_kind') == 'person' and isinstance(d.get('held_by'), str):
            for t_ in RX['tag'].findall(d['held_by']):
                claims.setdefault(t_, []).append(('held_by', {'exclude_setup': d.get('setup')}))
        act = bl.get('ACTION') if isinstance(bl.get('ACTION'), str) else ''
        for r_ in CUE_IN.get(sc.lang, []):
            for m in r_.finditer(act):
                claims.setdefault(m.group(1), []).append(('cue', {}))
        for tag in sorted(claims):
            if tag not in gone or tag not in sc.people:
                continue
            kinds = [k for k, _ in claims[tag]]
            hint = next((h for k, h in claims[tag] if h), {})
            forced = [k for k in ('setup', 'angle') if (b.force or {}).get(k)]
            what = ', '.join(dict.fromkeys(FIELD_WORDS.get(k, k) for k in kinds))
            msg = ('shot %d: the frame shows %s (%s) while WHERE puts %s out of frame' % (n, tag, what, tag))
            if hint and not forced:
                msg += '; engine: another %s for this shot' % ('angle' if 'exclude_angle' in hint else 'set-up')
            else:
                msg += '; change: force.setup or force.angle on beat %d, or a turn or move that brings %s into the field' % (
                    (b.src if isinstance(b.src, int) else b.i) + 1, tag)
                hint = {}
            hint = dict(hint, who=tag, field='beats[%d].force' % (b.src if isinstance(b.src, int) else b.i))
            out.append({'code': 'B-FIELD', 'severity': 'fix', 'shot': n, 'msg': msg, 'hint': hint})
    return out


FIELD_WORDS = {'subject': 'the shot is on them', 'partner': "the angle's partner", 'held_by': 'they hold the other side',
               'cue': 'an acting cue plays them'}
# fix-level findings whose re-solve hint the loop applies (their evidence is the plan's geometry and the resolved
# choices, never one language's words, so the EN and ZH builds of one spec re-solve alike)
APPLY_FIX = {'B-FIELD', 'B-SETUP3', 'B-REPEAT'}


def setup_use_fixes(sc):
    """2.3.0: a set-up used three times or more in a clip whose plan has three or more: the re-solve takes it off the
    first of its shots that another set-up can take (one that sees the face on this side of the line), so the third use
    goes; what stays is the CHECK B-SETUP3 of the plan."""
    own = plan_setups(sc)
    if len(own) < 3 or not sc.blk or not geometry_on(sc) or sc.spec.get('_no_geo_fix'):
        return []
    use = {}
    for b in sc.beats:
        if b.setup and b.angle != 'opener':
            use.setdefault(b.setup, []).append(b)
    out = []
    for k, bs in use.items():
        if len(bs) < 3:
            continue
        for b in bs:
            if b.force.get('setup'):
                continue
            alt = [x for x in own if x != k and x in sc.blk.setups and x not in (b.get('excl_setups') or ()) and
                   len(use.get(x, [])) < 2 and sees_ok(sc, b, x) and geo_ok(sc, b, x)[0]]
            if alt:
                out.append({'code': 'B-SETUP3', 'severity': 'fix', 'shot': b.i + 1,
                            'msg': 'shot %d: set-up %s serves %d shots; set-up %s can take this one' % (b.i + 1, k, len(bs), alt[0]),
                            'hint': {'exclude_setup': k, 'field': 'beats[%d].force.setup' % (b.src if isinstance(b.src, int) else b.i)}})
                break
    # two shots in a row from one set-up on one face (B-REPEAT): the re-solve tries the second elsewhere
    rows = [b for b in sc.beats if b.angle]
    for p, b in zip(rows, rows[1:]):
        if p.setup and p.setup == b.setup and same_face_pair(p, b) and not b.force.get('setup') and \
                any(x != b.setup and x in sc.blk.setups and sees_ok(sc, b, x) and geo_ok(sc, b, x)[0] for x in own):
            out.append({'code': 'B-REPEAT', 'severity': 'fix', 'shot': b.i + 1,
                        'msg': 'shots %d and %d: set-up %s on the face of %s twice' % (p.i + 1, b.i + 1, b.setup, b.get('fwho') or b.who),
                        'hint': {'exclude_setup': b.setup, 'field': 'beats[%d].force.setup' % (b.src if isinstance(b.src, int) else b.i)}})
    return out


def own_variants(sc, ph):
    """The writer's own forms of an engine phrase: '@teo 's right side' was 'his right side' or "Teo's right side"."""
    out = [ph]
    m = re.search(r"(@[a-z0-9_]+) ?'s", ph)
    if m:
        nm = (sc.name(m.group(1)) or '').lower() if m.group(1) in sc.people else ''
        for w in ('his', 'her', 'their', 'its') + ((nm + "'s",) if nm else ()):
            out.append(ph.replace(m.group(0), w))
    return out


def lang_findings(sc, fs):
    """DECISIONS #7: a word of the other language that the writer wrote (spec or bible) is a CHECK F-LANG (the engine
    cannot translate); one the engine wrote stays an error (L03)."""
    raw = (json.dumps(sc.spec, ensure_ascii=False) + json.dumps(sc.bible, ensure_ascii=False)).lower()
    out = []
    for f in fs:
        if f['code'] == 'L03' and f['severity'] == 'error':
            ws = ((f['hint'].get('translate') or {}).get('words') or [])
            # the writer's words of the other language (at least half of them as written; the rest are the engine's
            # same-language rewrites of that text, F-NEG or F-LIMBS) are F-LANG, a CHECK (DECISIONS #7)
            if ws and sum(1 for w in ws if str(w).lower() in raw) * 2 >= len(ws):
                f = dict(f, severity='check', code='F-LANG')
                pw = place_en_texts(sc)[1]
                if pw and all(str(w).lower() in pw for w in ws):
                    f = dict(f, severity='note')    # 2.3.2: only the place plan's English words: in the one NOTE
        elif f['code'] == 'B-OWNSIDE' and f['severity'] == 'error' and any(
                v in raw for v in own_variants(sc, str((f.get('hint') or {}).get('phrase') or '-').lower())):
            # the writer's own name of a thing ("the cord at the window's left end"): a CHECK naming it, never a
            # rewrite of a name (the engine rewrites the beats' own do, end and goal)
            f = dict(f, severity='check', msg=f['msg'] + ' (written in the spec or bible: say it in place words)')
        out.append(f)
    return out


FORCE_KEYS = {'B-SIDES': ('setup', 'angle', 'third'), 'B-SIDE': ('third', 'setup'), 'B-ANGLE': ('angle', 'setup'), 'B-SEES': ('angle', 'setup'),
              'B-VIEW': ('setup', 'angle'), 'B-OPENER': ('setup', 'angle', 'size'), 'L32': ('setup', 'angle'),
              'B-CARDVIEW': ('size',)}


def forced_findings(sc, fs):
    """: a blocking error on a shot whose own spec forces the choice it is about (force.setup, angle or third) is
    the writer's override: a CHECK naming the force, never a block (as a written `sees` is an override with a NOTE)."""
    out = []
    for f in fs:
        n = f.get('shot')
        keys = FORCE_KEYS.get(f['code'])
        if f['severity'] == 'error' and keys and isinstance(n, int) and 1 <= n <= len(sc.beats):
            fo = sc.beats[n - 1].force or {}
            hit = [k for k in keys if fo.get(k)]
            if hit:
                f = dict(f, severity='check', msg=f['msg'] + ' (the spec forces %s: the forced choice stays)' %
                         ', '.join('force.%s' % k for k in hit))
        out.append(f)
    return out


def exclusions(sc, errs):
    """Re-solve hints of the lint errors: {shot index: {'setups', 'angles', 'moves'}} (an error with a shot and no own
    hint excludes that shot's set-up)."""
    ex = {}
    for f in errs:
        n = f.get('shot')
        if not isinstance(n, int) or not 1 <= n <= len(sc.beats):
            continue
        b = sc.beats[n - 1]
        h = f.get('hint') or {}
        e = ex.setdefault(b.i, {'setups': set(), 'angles': set(), 'moves': set()})
        if h.get('exclude_angle'):
            e['angles'].add(h['exclude_angle'])
        if h.get('exclude_move'):
            e['moves'].add(h['exclude_move'])
        if h.get('exclude_setup'):
            e['setups'].add(h['exclude_setup'])
        if f['code'] in ('B-VIEW', 'B-SIDE', 'B-SEES', 'L32') and b.setup and not (b.force or {}).get('setup') and \
                b.angle != 'opener':
            e['setups'].add(h.get('setup') if f['code'] == 'B-VIEW' and h.get('setup') else b.setup)
    return {k: v for k, v in ex.items() if any(v.values())}


def lint_loop(sc, spec2, base, lang, out, carry, fresh, prev, text, blocks, attach):
    """ stage 5: render -> lint40.lint + Blocking.lint -> apply the fix hints (a re-solve with exclusions, the safe
    grammar normalise), at most three passes. Errors left are hard: the build writes <id>.blocked.prompt.txt (exit 3)."""
    excl = {}
    prev_v2 = prev if isinstance(prev, dict) and prev.get('version') == 2 else None
    fs = []
    geo_fixed = False
    for k in range(LINT_PASSES + 1):
        R = resolved_v2(sc, text, blocks, 0)
        fs = forced_findings(sc, lang_findings(sc, LN.lint(text, blocks, R, sc.lang, prev=prev_v2, hooks=[lint_hook(sc), zh_hook(sc)])))
        if k == LINT_PASSES:
            break
        errs = [f for f in fs if f['severity'] == 'error' or (f['severity'] == 'fix' and f['code'] in APPLY_FIX)]
        if any(f['code'] in ('B-SETUP3', 'B-REPEAT') and f['severity'] == 'fix' for f in errs):
            geo_fixed = True
        changed = False
        new = exclusions(sc, errs)
        grew = False
        for i, e in new.items():
            cur = excl.setdefault(i, {'setups': [], 'angles': [], 'moves': []})
            for key in ('setups', 'angles', 'moves'):
                add = [x for x in sorted(e[key]) if x not in cur[key]]
                if add:
                    cur[key] += add
                    grew = True
        if grew:
            sc2 = resolve(dict(spec2, _excl=excl), base, lang=lang, out=out, carry=carry, fresh=fresh, prev=prev)
            sc2.lint_passes = k + 1
            sc2._writer_words = getattr(sc, '_writer_words', None)     # the same spec and bible, read once
            t2, b2, a2 = render(sc2)
            sc2.attach = a2
            sc, text, blocks, attach = sc2, t2, b2, a2
            changed = True
        if any((f.get('hint') or {}).get('normalise') for f in fs):
            nb = [(name, LN.normalise(t, sc.lang)[0]) for name, t in blocks]
            if nb != blocks:
                blocks = nb
                text = '\n\n'.join(t for _, t in blocks) + '\n'
                changed = True
        if not changed:
            break
    fs = forced_findings(sc, fs)
    if geometry_on(sc) and any(f['severity'] == 'error' for f in fs) and not spec2.get('_no_geo_fix'):
        # 2.3.0: the set-up variety re-solve left an error the loop could not mend: the plan without it
        sp_ = dict(spec2, _no_geo_fix=True)
        sc1 = resolve(sp_, base, lang=lang, out=out, carry=carry, fresh=fresh, prev=prev)
        sc1._writer_words = getattr(sc, '_writer_words', None)
        t1, b1, a1 = render(sc1)
        sc1.attach = a1
        return lint_loop(sc1, sp_, base, lang, out, carry, fresh, prev, t1, b1, a1)
    fs = [f for f in fs if not (f['code'] in ('B-SETUP3', 'B-REPEAT') and f['severity'] == 'fix')]   # 2.3.0: the plan's CHECKs report what stays
    # 2.2.0: a move seen left to right in one shot and right to left in the next (B-DIR) that the re-solve could not
    # mend is a continuity CHECK with the remedies, never a blocked build
    fs = [dict(f, severity='check', msg=f['msg'] + '; the re-solve found no set-up pair that keeps one direction. Advice: split '
               'the move at the cut into two moves (one per shot), or force both shots onto set-ups on the same side '
               '(force.setup), or start the move after the cut') if f['code'] == 'B-DIR' and f['severity'] == 'error' else f
          for f in fs]
    sc.lint_findings = fs
    sc.lint_errors = [f for f in fs if f['severity'] == 'error']
    sc.lint_excl = excl
    for f in fs:
        if f['code'] == 'L33' and (f.get('hint') or {}).get('compact_rows') and (getattr(sc, 'head_info', None) or {}).get('compact_rows'):
            continue    # the head audit already wrote the rows compact and reported the head's size once
        if f['severity'] in ('check', 'question'):
            sc.checks.append(('shot %d' % f['shot'] if f.get('shot') else 'lint', f['code'], f['msg']))
        elif f['severity'] == 'fix':
            # a fix the loop could not apply (no re-solve hint, or the hint is a text the engine
            # writes elsewhere) is never left silently in settings.json: it is a CHECK under FIX BEFORE DELIVERING
            sc.checks.append(('shot %d' % f['shot'] if f.get('shot') else 'lint', f['code'], f['msg'] + LEFT_FIX))
    return sc, text, blocks, attach


def write_blocked(sc, text, blocks, attach, out, dry=False):
    """Hard lint errors: no deliverable prompt; <id>.blocked.prompt.txt carries FIX BEFORE DELIVERING (each error with
    the field to change) above the prompt as built, and <id>.blocked.settings.json the findings."""
    if dry or not out:
        return 0, False
    os.makedirs(out, exist_ok=True)
    head = ['FIX BEFORE DELIVERING — this prompt is blocked by %d lint error%s; change the field each one names and build again:'
            % (len(sc.lint_errors), '' if len(sc.lint_errors) == 1 else 's')]
    for f in sc.lint_errors:
        h = f.get('hint') or {}
        fld = h.get('field') or (h.get('translate') or {}).get('field') or h.get('engine_bug') and 'engine: %s' % h['engine_bug'] or '-'
        head.append('  ERROR %s%s: %s (field: %s)' % (f['code'], (' shot %d' % f['shot']) if f.get('shot') else '', f['msg'], fld))
    with open(os.path.join(out, sc.file_id + '.blocked.prompt.txt'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(head) + '\n\n' + text)
    st = settings(sc, attach)
    with open(os.path.join(out, sc.file_id + '.blocked.settings.json'), 'w', encoding='utf-8') as fh:
        json.dump(st, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    return 0, True


def cmd_build(a, show_only=False):
    spec, err = read_spec(a.spec)
    if spec is None:
        print('scene: the spec %s could not be read (%s); no prompt written.' % (a.spec, err))
        return 2
    base = os.path.dirname(os.path.abspath(a.spec))
    out = a.out or os.path.join(base, 'out')
    if getattr(a, 'have', None):
        try:
            spec['_have'] = read_have(a.have)
        except OSError as e:
            print('scene: the inventory %s could not be read (%s); no prompt written.' % (a.have, e))
            return 2
    spec['_user_lang'] = getattr(a, 'user_lang', None) or 'en'
    if getattr(a, 'layout', None):
        spec['_layout'] = a.layout
    if getattr(a, 'writer', None):
        spec['_writer'] = a.writer
    if getattr(a, 'geometry', None):
        spec['_geometry'] = a.geometry
    if getattr(a, 'frame_words', None):
        spec['_frame_words'] = a.frame_words
    if getattr(a, 'insert_move', None):
        spec['_insert_move'] = a.insert_move
    if getattr(a, 'fight_shots', None):
        spec['_fight_shots'] = a.fight_shots
    if getattr(a, 'close_word', None):
        spec['_close_word'] = a.close_word
    if getattr(a, 'blow_swing', None):
        spec['_blow_swing'] = a.blow_swing
    try:
        sc = build_one(spec, base, lang=a.lang, out=out, fresh=getattr(a, 'fresh', False), show_only=show_only)
        if getattr(sc, 'lint_errors', None):
            return 3        # hard lint errors; <id>.blocked.prompt.txt names the fields
    except AR.AssetError as e:
        print('scene: asset mismatch: %s' % e)
        return 3
    except TemplateError as e:  # a hard build error, exit 3
        print('scene: HARD ERROR (L01) %s; no prompt written. This is a template bug: report it with the spec.' % e)
        return 3
    except Exception as e:  # a crash names its cause; no prompt is written
        # an engine crash has its own exit code (4); exit 2 stays the schema's
        print('scene: the build stopped (%s: %s); no prompt written. This is an engine bug (exit 4): report it with the spec.'
              % (type(e).__name__, e))
        return 4
    return 0


def _shots_arg(s, n):
    out = []
    for x in re.split(r'[,\s]+', s or ''):
        if x.isdigit() and 1 <= int(x) <= n:
            out.append(int(x))
    return out


def file_id_of(spec, lang):
    sid = str(spec.get('id') or 'scene')
    if lang and lang != (spec.get('lang') or default_lang()):
        return sid + '_' + lang
    return sid


def cmd_reroll(a):
    """each
    rerolled shot writes its current (set-up, angle, move) into the beat's `reroll_avoid`; the solver takes that
    combination off (-100) and chooses the next best. When nothing else fits, the report says "same choice"."""
    spec, err = read_spec(a.spec)
    if spec is None:
        print('scene: the spec could not be read (%s).' % err)
        return 2
    try:
        with open(a.spec, encoding='utf-8-sig') as f:
            raw = json.load(f)     # the spec as written: the file keeps its own form
    except (OSError, ValueError) as e:
        print('scene: the spec could not be read (%s).' % e)
        return 2
    base = os.path.dirname(os.path.abspath(a.spec))
    out = a.out or os.path.join(base, 'out')
    if getattr(a, 'have', None):
        spec['_have'] = read_have(a.have)
    sc = build_one(spec, base, lang=a.lang, out=out, quiet=True, show_only=True)
    shots = _shots_arg(a.shot, len(sc.beats))
    mv = lambda b_: R6.move_key(b_) if cam_v2(sc) else b_.move     # the move key the resolved.json holds
    table0 = {b.i + 1: [b.setup, b.angle, mv(b), b.size] for b in shot_rows(sc)}
    rbeats = raw.get('beats') or []
    before = {}
    for s_ in shots:
        sb = sc.beats[s_ - 1]
        if sb.src >= len(rbeats) or not isinstance(rbeats[sb.src], dict):
            continue
        b = rbeats[sb.src]
        k = 'roll_split' if sb.part else 'roll'
        b[k] = int(b.get(k, 0)) + 1
        ak = 'reroll_avoid_split' if sb.part else 'reroll_avoid'
        trip = [sb.setup, sb.angle, sb.move]
        lst = b.setdefault(ak, [])
        if trip not in lst:
            lst.append(trip)
        before[s_] = [sb.setup, sb.angle, mv(sb)]
    fid = file_id_of(spec, a.lang)
    _, v0 = load_prev(out, fid)
    with open(a.spec, 'w', encoding='utf-8') as f:
        json.dump(raw, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print('reroll: shot%s %s: asking for a new choice (the old set-up, angle and move are written into the beat as reroll_avoid)'
          % ('s' if len(shots) > 1 else '', ', '.join(map(str, shots)) or 'none'))
    code = cmd_build(a)
    res, v = load_prev(out, fid)
    if v0 and v == v0:
        # the build wrote no new bundle (the prompt is the same text): nothing changed, and the report says so
        for s_, trip in sorted(before.items()):
            print('reroll: shot %d: same choice (%s, %s, %s): no other set-up, angle or move fits this beat; change its '
                  'force or type' % ((s_,) + tuple(trip)))
        print('reroll: unchanged: the prompt is the same text (no new version written)')
        return code
    now = {s_['n']: [s_.get('setup'), s_.get('angle'), s_.get('move')] for s_ in (res or {}).get('shots', [])}
    for s_, trip in sorted(before.items()):
        new = now.get(s_)
        if new == trip:
            print('reroll: shot %d: same choice (%s, %s, %s): no other set-up, angle or move fits this beat; change its force or type'
                  % ((s_,) + tuple(trip)))
        elif new:
            print('reroll: shot %d: %s' % (s_, '; '.join('%s %s → %s' % (n, o, w) for n, o, w in zip(('set-up', 'angle', 'move'), trip, new) if o != w)))
    # a shot that was not asked for but changed with them is named (the solver keeps neighbouring shots
    # apart, so a new choice can move the next one); `freeze --shot` pins a shot that must stay
    full = {s_['n']: [s_.get('setup'), s_.get('angle'), s_.get('move'), s_.get('size')] for s_ in (res or {}).get('shots', [])}
    moved = [n for n in sorted(full) if n not in before and n in table0 and full[n] != table0[n]]
    if moved:
        print('reroll: shot%s %s changed too (the solver keeps neighbouring shots apart); freeze --shot %s before a reroll '
              'keeps them' % ('s' if len(moved) > 1 else '', ', '.join(map(str, moved)), ','.join(map(str, moved))))
    return code


BUNDLE_EXT = ('.prompt.txt', '.refs.txt', '.settings.json', '.resolved.json', '.payload.json', '.payload.md5', '.shots.md',
              '.lines.srt')


def cmd_deliver(a):
    """4.0 B43 (A05: --fresh, version bumps and wiped folders to get a clean delivered file): copy the latest bundle of
    the spec to <id>.final.* (prompt, refs, settings, resolved, payload and its md5, the shot list), the files to send."""
    spec, err = read_spec(a.spec)
    if spec is None:
        print('scene: the spec could not be read (%s).' % err)
        return 2
    base = os.path.dirname(os.path.abspath(a.spec))
    out = a.out or os.path.join(base, 'out')
    fid = file_id_of(spec, a.lang)
    v, path = latest_version(out, fid)
    if not v:
        print('scene deliver: no built bundle of %s in %s; build it first.' % (fid, out))
        return 2
    name = bundle_name(fid, v)
    try:
        AR.guard_file(out, name, a.spec)
    except AR.AssetError as e:
        print('scene deliver: NOT delivered. %s' % e)
        return 3
    why = stale_reasons(a.spec, out, fid)
    if why and not getattr(a, 'allow_stale', False):
        # cd 1.2.5: the latest bundle is not the build of this spec: nothing is copied
        print('scene deliver: NOT delivered. %s. Build the spec again, then deliver.' % '; '.join(why))
        if os.path.exists(os.path.join(out, fid + '.final.prompt.txt')):
            print('scene deliver: %s.final.* in %s is the earlier delivery, not this spec.' % (fid, out))
        print('scene deliver: --allow-stale delivers %s as it was built.' % name)
        return 3
    if why:
        print('scene deliver: --allow-stale: %s is delivered as it was built (%s).' % (name, '; '.join(why)))
    if not os.path.exists(os.path.join(out, name + STAMP_EXT)):
        # cd 1.2.6: a bundle of an earlier engine is delivered, and the line says what was not checked
        print('scene deliver: %s has no stamp (built before 1.2.5), so it is NOT checked against the spec. Build the spec '
              'again to stamp it.' % name)
    done = []
    for ext in BUNDLE_EXT:
        src = os.path.join(out, name + ext)
        if os.path.exists(src):
            dst = os.path.join(out, fid + '.final' + ext)
            with open(src, 'rb') as f:
                data = f.read()
            with open(dst, 'wb') as f:
                f.write(data)
            done.append(os.path.basename(dst))
    with open(os.path.join(out, name + '.prompt.txt'), 'rb') as f:
        md5 = hashlib.md5(f.read()).hexdigest()
    print('deliver: %s v%d -> %s (%s); prompt md5 %s' % (fid, v, ', '.join(done), out, md5))
    return 0


def cmd_freeze(a):
    spec, err = read_spec(a.spec)
    if spec is None:
        print('scene: the spec could not be read (%s).' % err)
        return 2
    base = os.path.dirname(os.path.abspath(a.spec))
    out = a.out or os.path.join(base, 'out')
    sc = build_one(spec, base, lang=a.lang, out=out, quiet=True, show_only=True)
    try:
        with open(a.spec, encoding='utf-8-sig') as fh:
            raw = json.load(fh)     # the file keeps its own form (no schema coercion, no internal keys written back)
    except (OSError, ValueError):
        raw = {k: v for k, v in spec.items() if not k.startswith('_')}
    beats = raw.get('beats') or []
    shots = _shots_arg(a.shot, len(sc.beats))
    for s in shots:
        b = sc.beats[s - 1]
        f = beats[b.src].setdefault('force_split' if b.part else 'force', {})
        for k in ('angle', 'move', 'size', 'view', 'setup', 'height', 'third'):
            if b.get(k) and not (k == 'move' and b.move_text):
                f[k] = b[k]
        if b.centre:
            f['third'] = 'centre'       # a shot centred on request stays centred
    with open(a.spec, 'w', encoding='utf-8') as fh:
        json.dump(raw, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    spec = read_spec(a.spec)[0] or spec
    print('freeze: shots %s pinned in force; later changes leave them as they are' % (', '.join(map(str, shots)) or 'none'))
    build_one(spec, base, lang=a.lang, out=out, show_only=True)
    return 0


# ---------------------------------------------------------------- film: many parts, one bible

PART_RX = re.compile(r'^(P\d+[A-Za-z0-9_]*)\.json$')


def _natural(s):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)', s)]


def film_parts(folder, notes=None):
    """every *.json of the folder except
    the bible is a part when it has beats or a brief; the order follows the `continues` chain, then `order`, then the
    name."""
    notes = notes if notes is not None else []
    raw = {}
    for nm in sorted(os.listdir(folder), key=_natural):
        if not nm.endswith('.json') or nm == 'bible.json' or nm.startswith('.'):
            continue
        try:
            with open(os.path.join(folder, nm), encoding='utf-8-sig') as f:
                d = json.load(f)
        except (OSError, ValueError) as e:
            notes.append('%s could not be read (%s); skipped.' % (nm, e))
            continue
        if not isinstance(d, dict) or not ('beats' in d or 'brief' in d):
            notes.append('%s is not a part (no beats, no brief); skipped.' % nm)
            continue
        raw[nm[:-5]] = d

    def key(pid):
        o = raw[pid].get('order')
        return (o if isinstance(o, (int, float)) and not isinstance(o, bool) else float('inf'), _natural(pid))
    ids_of = {pid: str(d.get('id') or pid) for pid, d in raw.items()}
    by_id = {}
    for pid, i in ids_of.items():
        by_id.setdefault(i, pid)
        by_id.setdefault(pid, pid)
    placed, out = set(), []
    while len(out) < len(raw):
        ready = [p for p in raw if p not in placed and (by_id.get(str(raw[p].get('continues'))) in placed or
                                                       by_id.get(str(raw[p].get('continues'))) is None or not raw[p].get('continues'))]
        if not ready:
            rest = sorted((p for p in raw if p not in placed), key=key)
            notes.append('the continues chain loops through %s; those parts are built in name order.' % ', '.join(rest))
            ready = rest
        nxt = min(ready, key=key)
        placed.add(nxt)
        out.append(nxt + '.json')
    return out


def cmd_film(a):
    lib()     # the library is loaded before anything reads RX
    folder = a.folder
    if not os.path.isdir(folder):
        print('scene film: %s is not a folder.' % folder)
        return 2
    t0 = time.perf_counter()
    bible_p = os.path.join(folder, 'bible.json')
    try:
        with open(bible_p, encoding='utf-8-sig') as f:
            bible = json.load(f)
    except (OSError, ValueError) as e:
        print('scene film: %s could not be read (%s).' % (bible_p, e))
        return 2
    if not isinstance(bible, dict) or any(k in bible and not isinstance(bible[k], dict) for k in ('people', 'things', 'places')):
        print('scene film: %s must be an object whose people, things and places are objects.' % bible_p)
        return 2
    if 'pairs' in bible and not (isinstance(bible['pairs'], list) and all(isinstance(p, list) and all(isinstance(x, str) for x in p) for p in bible['pairs'])):
        print('scene film: "pairs" in %s must be a list of lists of keys.' % bible_p)
        return 2
    _b, _n, berrs = load_bible_checked(bible_p)     # the film's bible against the schema
    if berrs:
        print('scene film: %s does not match the schema (python3 g40.py schema prints it): %s' % (bible_p, '; '.join(berrs[:12])))
        return 2
    out = a.out or os.path.join(folder, 'out')
    have_items = None
    if getattr(a, 'have', None):
        try:
            have_items = read_have(a.have)
        except OSError as e:
            print('scene film: the inventory %s could not be read (%s).' % (a.have, e))
            return 2
    tips_ = []
    parts = film_parts(folder, tips_)
    if not parts:
        print('scene film: no part spec in %s (every *.json except bible.json with beats or a brief is a part).' % folder)
        for t in tips_:
            print('tip: ' + t)
        return 2
    want = {p.upper() for p in (a.part or [])}
    carries = {}
    blocked, crashed = {}, []
    film_card_used = set()
    used = {'people': set(), 'things': set(), 'places': set()}
    built = []
    refs_rows = []
    appear = {}
    # a stranger without a sheet in two parts or more gets a sheet request in every part it is in
    seen_in = {}
    for nm in parts:
        sp0, _ = read_spec(os.path.join(folder, nm), bible_default='bible.json')
        if sp0 is None:
            continue
        for c in (sp0.get('cast') or []) + (sp0.get('extras') or []) + [f.get('who') for f in (sp0.get('far') or []) if isinstance(f, dict)]:
            P = (bible.get('people') or {}).get(c) or {}
            if isinstance(c, str) and not c.startswith('@') and not P.get('sheet') and P.get('kind') not in ('group', 'animal'):
                seen_in.setdefault(c, []).append(nm[:-5])
    recurring = {c: ps for c, ps in seen_in.items() if len(set(ps)) >= 2}
    for nm in parts:
        pid = nm[:-5]
        spec, err = read_spec(os.path.join(folder, nm), bible_default='bible.json')
        if spec is None:
            tips_.append('%s could not be read (%s).' % (nm, err))
            continue
        spec['_recurring'] = recurring
        if have_items is not None:
            spec['_have'] = have_items
        spec['_user_lang'] = getattr(a, 'user_lang', None) or 'en'
        if getattr(a, 'layout', None):
            spec['_layout'] = a.layout
        if getattr(a, 'writer', None):
            spec['_writer'] = a.writer
        if getattr(a, 'geometry', None):
            spec['_geometry'] = a.geometry
        if getattr(a, 'frame_words', None):
            spec['_frame_words'] = a.frame_words
        if getattr(a, 'insert_move', None):
            spec['_insert_move'] = a.insert_move
        if getattr(a, 'fight_shots', None):
            spec['_fight_shots'] = a.fight_shots
        if getattr(a, 'close_word', None):
            spec['_close_word'] = a.close_word
        if getattr(a, 'blow_swing', None):
            spec['_blow_swing'] = a.blow_swing
        spec.setdefault('bible', 'bible.json')
        spec.setdefault('id', pid)
        spec['_film'] = True
        spec['_film_card_used'] = sorted(film_card_used)
        for c in (spec.get('cast') or []) + (spec.get('extras') or []):
            used['people'].add(c)
            appear.setdefault(c, []).append(pid)
            if c not in (bible.get('people') or {}):
                tips_.append('%s: %s has no module in the bible; the part writes it from defaults.' % (pid, c))
        for f in spec.get('far') or []:
            if isinstance(f, dict) and f.get('who'):
                used['people'].add(f['who'])
        for k in (spec.get('props') or {}):
            used['things'].add(k)
            if k not in (bible.get('things') or {}):
                tips_.append('%s: the prop "%s" has no module in the bible.' % (pid, k))
        if isinstance(spec.get('place'), str):
            used['places'].add(spec['place'])
            if spec['place'] not in (bible.get('places') or {}):
                tips_.append('%s: the place "%s" has no module in the bible.' % (pid, spec['place']))
        carry = carries.get(spec.get('continues')) if spec.get('continues') else None
        if spec.get('continues') and str(spec.get('continues')) in blocked:
            # a blocked part's end state is never carried; the next part is a clean cut until it builds
            tips_.append('%s: continues %s, which is blocked; it is joined as a clean cut until %s builds.' % (
                pid, spec['continues'], spec['continues']))
            carry = {}
        elif spec.get('continues') and carry is None:
            carry = carry_for(spec, out, folder)
        skip = want and pid.upper() not in want
        try:
            sc = film_part(a, spec, folder, out, carry, skip, pid, tips_)
        except AR.AssetError as e:
            print('scene film: %s: asset mismatch: %s' % (pid, e))
            return 3
        except Exception as e:  # one part that cannot build is a tip; the film goes on
            tips_.append('%s: the build stopped (%s: %s); this is an engine bug (exit 4): report it with the part.'
                         % (pid, type(e).__name__, e))
            crashed.append(pid)
            continue
        if getattr(sc, 'lint_errors', None) and a.mode == 'build' and not skip:
            blocked[pid] = sc
            blocked[str(spec.get('id'))] = sc
            built.append(sc)
            continue
        carries[pid] = end_state(sc)
        if str(spec.get('id')) != pid:
            carries[str(spec.get('id'))] = carries[pid]
        if sc.place_key and any(sc.setups.get(b.setup, {}).get('card') for b in sc.beats):
            film_card_used.add(sc.place_key)
        # modules rewritten by a fix: fix them once in the bible
        for where, code, before, after in sc.fixes:
            if where.startswith('bible'):
                tips_.append('%s: %s rewrote the bible text (%s); fix it once in the bible so every part carries the same words.'
                             % (pid, code, where))
        # join checks: sides and props carried
        if carry:
            # the join test: in the same place, everyone starts where the previous part
            # ended (B-TELEPORT), the same people are present, each facing within 45 degrees
            pe = carry.get('blocking') if isinstance(carry.get('blocking'), dict) else None
            if getattr(sc, 'blk', None) and pe and carry.get('place') == (sc.place_key or T(sc.place.get('name'), 'en')):
                for f in sc.blk.findings:
                    if f['code'] == 'B-TELEPORT' and f['shot'] is None:
                        tips_.append('%s: join from %s: %s' % (pid, spec.get('continues'), f['msg']))
                now = {t for t, st in sc.blk.start.items() if st.get('present')}
                was = {t for t, st in pe.items() if isinstance(st, dict) and st.get('present')}
                if now != was:
                    tips_.append('%s: join from %s: present at the end there: %s; at the start here: %s.' % (
                        pid, spec.get('continues'), ', '.join(sorted(was)) or 'nobody', ', '.join(sorted(now)) or 'nobody'))
                for t, st in pe.items():
                    st0 = sc.blk.start.get(t) or {}
                    if isinstance(st, dict) and st.get('present') and st0.get('present') and st.get('faces') is not None \
                            and st0.get('faces') is not None and abs(BK.wrap180(float(st0['faces']) - float(st['faces']))) > 45:
                        tips_.append('%s: join from %s: %s turns %d degrees across the cut.' % (
                            pid, spec.get('continues'), t, abs(BK.wrap180(float(st0['faces']) - float(st['faces'])))))
            for k, pv in (carry.get('props') or {}).items():
                now = (sc.props.get(k) or {}).get('holder') if isinstance(sc.props.get(k), dict) else None
                if pv.get('holder') and now and now != pv['holder']:
                    tips_.append('%s: %s ended in %s\'s hand in %s and starts in %s\'s here.' % (pid, k, pv['holder'], spec.get('continues'), now))
        refs_rows.append('%s\t%s' % (pid, ','.join(x[0] for x in sc.attach) or 'none'))
        built.append(sc)
    if not built:
        for t in dict.fromkeys(tips_):
            print('tip: ' + t)
        print('scene film: no part could be built.')
        return 4 if crashed else 2
    code = film_tail(a, bible, used, built, appear, want, tips_, refs_rows, out, t0)
    # a blocked part is reported as blocked and the film exits 3 (an engine crash in a part: 4)
    nb = sorted({sc_.file_id for sc_ in blocked.values()})
    if nb:
        print('scene film: BLOCKED %s (no deliverable prompt; <id>.blocked.prompt.txt names the fields); exit 3' % ', '.join(nb))
        return 3
    if crashed:
        print('scene film: the build stopped in %s; exit 4' % ', '.join(crashed))
        return 4
    return code


def film_part(a, spec, folder, out, carry, skip, pid, tips_):
    """Build or check one part of a film (cmd_film); returns its scene."""
    if a.mode == 'build' and not skip:
        sc = build_one(spec, folder, lang=a.lang, out=out, carry=carry, quiet=True, fresh=getattr(a, 'fresh', False))
        jr = join_route(sc)
        if getattr(sc, 'lint_errors', None):
            # a blocked part says so, with each error and its field (4.0 printed "v0 written")
            print('%-6s BLOCKED · %d lint error%s · %s.blocked.prompt.txt' % (pid, len(sc.lint_errors), '' if len(sc.lint_errors) == 1 else 's',
                                                                         sc.file_id))
            for f in sc.lint_errors:
                h = f.get('hint') or {}
                fld = h.get('field') or (h.get('translate') or {}).get('field') or (('engine: %s' % h['engine_bug']) if h.get('engine_bug') else '-')
                print('  ERROR %-11s %s: %s (field: %s)' % (f['code'], ('shot %d' % f['shot']) if f.get('shot') else '-', f['msg'][:200], fld))
            return sc
        print('%-6s %s · %d shots · %d s · %s%s' % (pid, 'v%d written' % sc.version if sc.wrote else 'unchanged (v%d)' % sc.version,
                                                 len(sc.beats), sc.dur, sc.register,
                                                 (' · join %s from %s' % (jr['route'], spec['continues'])) if jr else ''))
        # 2.0.2: each part's QUESTIONs and CHECKs are printed, as a single build prints them (they were only in settings.json)
        checks = list(dict.fromkeys(sc.checks))
        if sc.asks or checks:
            print('FIX BEFORE DELIVERING %s (%d):' % (pid, len(sc.asks) + len(checks)))
            for q, an in sc.asks:
                print('  QUESTION: %s' % q)
                print('    built with: %s' % an)
            if REPORT_FULL:
                for where, code, what in checks:
                    print('  CHECK %-11s %s: %s' % (code, where, what))
            elif checks:
                print('  CHECKS (%d, advisory): %s; --verbose lists them' % (len(checks), ', '.join(dict.fromkeys(c for _, c, _ in checks))))
        return sc
    sc = build_one(spec, folder, lang=a.lang, out=out, carry=carry, quiet=True, dry=True, show_only=True)
    sid = sc.file_id
    v, pp = latest_version(out, sid)
    if not v:
        tips_.append('%s: not built yet; "g40.py film build" writes it.' % pid)
    else:
        with open(pp, encoding='utf-8') as fh:
            disk = fh.read()
        if disk != sc.text:
            k = 0
            while k < min(len(disk), len(sc.text)) and disk[k] == sc.text[k]:
                k += 1
            tips_.append('%s: drift — %s differs from what build writes at char %d (build "…%s…", disk "…%s…"); '
                         'change the part spec or the bible, then build.' % (pid, os.path.basename(pp), k,
                                                                             sc.text[max(0, k - 20):k + 30].replace('\n', ' / '),
                                                                             disk[max(0, k - 20):k + 30].replace('\n', ' / ')))
    print('%-6s checked · %d shots · %d s' % (pid, len(sc.beats), sc.dur))
    return sc


def film_tail(a, bible, used, built, appear, want, tips_, refs_rows, out, t0):
    """The film's closing checks: unused modules, pairs, recurring strangers, rare characters, refs.tsv."""
    # the bible once
    for kind in ('people', 'things', 'places'):
        for k in (bible.get(kind) or {}):
            if k not in used[kind] and not want:
                tips_.append('module %s "%s": no part uses it.' % (kind[:-1] if kind != 'people' else 'person', k))
    for pr in bible.get('pairs') or []:
        if isinstance(pr, list) and len(pr) >= 2:
            for sc in built:
                have = [x for x in pr if x in sc.people and (x in sc.cast or x in sc.extras) or x in sc.props]
                if have and len(have) < len(pr):
                    tips_.append('%s: uses %s without %s (pair %s).' % (sc.id, ', '.join(have), ', '.join(x for x in pr if x not in have), ' + '.join(pr)))
    for p, ps in sorted(appear.items()):
        P = (bible.get('people') or {}).get(p) or {}
        if len(set(ps)) >= 2 and not P.get('sheet') and not p.startswith('@'):
            tips_.append('stranger "%s" appears in %d parts (%s) with words only, expect drift: make a character sheet from the design '
                         'line (with a sheet 0 of 20 identity breaks, without 5 of 13).' % (p, len(set(ps)), ', '.join(ps)))
    rare = []
    blob = json.dumps(bible, ensure_ascii=False)
    for ch in sorted(set(RX['han'].findall(blob))):
        if ch not in sc_common() and not _gb1(ch):      # a character is listed only when it is rare
            rare.append(ch)
    if rare:
        tips_.append('bible: rare characters %s; fix them once in the bible.' % ' '.join(rare))
    if a.mode == 'build' and refs_rows and not want:
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, 'refs.tsv'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(refs_rows) + '\n')
        print('references per part -> %s' % os.path.join(out, 'refs.tsv'))
    for t in dict.fromkeys(tips_):
        print('tip: ' + t)
    if not tips_:
        print('film: every module word for word in every part; joins hold.')
    print('time: %.3f s for %d parts' % (time.perf_counter() - t0, len(built)))
    return 0



# ---------------------------------------------------------------- cd 1.2.4: set one field without rewriting the file by hand
def _set_path(path):
    """beats[0].force.view, beats.0.force.view or people["@a"].want -> a list of keys and indices."""
    out = []
    for m in re.finditer(r'\[\s*"([^"]+)"\s*\]|\[\s*(-?\d+)\s*\]|([^.\[\]]+)', path):
        k, i, w = m.groups()
        if k is not None:
            out.append(k)
        elif i is not None:
            out.append(int(i))
        else:
            out.append(int(w) if re.fullmatch(r'-?\d+', w) else w)
    return out


def cmd_set(a):
    """g40.py set FILE PATH VALUE [PATH VALUE ...] | --unset PATH: edits fields of a spec, acting file or bible in
    place (VALUE is read as JSON, else as text) and prints each change; the agent never re-types the whole file."""
    with open(a.file, encoding='utf-8') as fh:
        data = json.load(fh)
    pairs = list(a.pairs or [])
    if len(pairs) % 2:
        print('set: give PATH VALUE pairs (an odd number of arguments was given)')
        return 2
    ops = [(pairs[i], pairs[i + 1], False) for i in range(0, len(pairs), 2)] + [(p, None, True) for p in (a.unset or [])]
    if not ops:
        print('set: nothing to set')
        return 2
    for path, raw, unset in ops:
        keys = _set_path(path)
        if not keys:
            print('set: empty path')
            return 2
        node = data
        for j, k in enumerate(keys[:-1]):
            nxt = keys[j + 1]
            if isinstance(node, list):
                if not isinstance(k, int) or not -len(node) <= k < len(node):
                    print('set: %s: index %s is outside the list (%d items)' % (path, k, len(node)))
                    return 2
                node = node[k]
            elif isinstance(node, dict):
                if k not in node or node[k] is None:
                    if unset:
                        print('set: %s: nothing there' % path)
                        return 2
                    node[k] = [] if isinstance(nxt, int) else {}
                node = node[k]
            else:
                print('set: %s: %s is not an object or a list' % (path, '.'.join(map(str, keys[:j + 1]))))
                return 2
        last = keys[-1]
        old = (node[last] if isinstance(node, dict) and last in node else
               node[last] if isinstance(node, list) and isinstance(last, int) and -len(node) <= last < len(node) else None)
        if unset:
            if isinstance(node, dict) and last in node:
                del node[last]
            elif isinstance(node, list) and isinstance(last, int) and -len(node) <= last < len(node):
                node.pop(last)
            else:
                print('set: %s: nothing there' % path)
                return 2
            print('unset %s (was %s)' % (path, json.dumps(old, ensure_ascii=False)[:80]))
            continue
        try:
            val = json.loads(raw)
        except (ValueError, TypeError):
            val = raw
        if isinstance(old, str) and not isinstance(val, str) and not raw.lstrip().startswith(('[', '{')):
            val = raw                          # a text field stays text: view "47", not 47
        if isinstance(node, list):
            if last == len(node):
                node.append(val)
            elif isinstance(last, int) and -len(node) <= last < len(node):
                node[last] = val
            else:
                print('set: %s: index %s is outside the list (%d items)' % (path, last, len(node)))
                return 2
        elif isinstance(node, dict):
            node[last] = val
        else:
            print('set: %s: the parent is not an object or a list' % path)
            return 2
        print('set %s: %s → %s' % (path, json.dumps(old, ensure_ascii=False)[:80], json.dumps(val, ensure_ascii=False)[:80]))
    tmp = a.file + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write('\n')
    os.replace(tmp, a.file)
    return 0

def main(argv=None):
    ap = argparse.ArgumentParser(prog='g40.py', description='higgsfield_scene_prompt_skill ' + ENGINE_VERSION + ': the script writes the Seedance prompt (Chinese by default).')
    sp = ap.add_subparsers(dest='cmd')
    for name in ('build', 'show', 'reroll', 'freeze'):
        p = sp.add_parser(name)
        p.add_argument('spec')
        p.add_argument('--lang', choices=['en', 'zh'], help='the prompt language: zh by default, en on request')
        p.add_argument('--out')
        p.add_argument('--verbose', action='store_true', help='print every CHECK and NOTE (the full report is always in out/<id>.report.txt)')
        p.add_argument('--have', help='a file listing the made pictures (tags or sheet names, one per line, or a JSON list)')
        p.add_argument('--user-lang', dest='user_lang', default='en', help='the language of the shot list <id>.shots.md (en)')
        p.add_argument('--layout', choices=['A', 'B'], help='A = the SHOT LIST in the head (default), B = the label row opens each shot')
        p.add_argument('--speech', choices=['v1', 'v2'], help='v2 = spoken-line delivery v2 (also env SCENE_SPEECH=v2)')
        p.add_argument('--camera', choices=['v1', 'v2'], help='v2 = one carried move per shot (also env SCENE_CAMERA=v2)')
        p.add_argument('--writer', choices=['v2', 'classic'], help='v2 = the five-part prompt (default); classic = the 1.x block layout')
        p.add_argument('--geometry', choices=['on', 'off'], help='on = the frame geometry (default; also the spec\'s `geometry`, '
                       'env SCENE_GEOMETRY); off = the 2.2.0 cast lines, thirds and set-ups')
        p.add_argument('--frame-words', dest='frame_words', choices=['full', 'plain'],
                       help='plain = no frame thirds or sides, no stops or turns at a second, the hit mechanics once, no sun '
                       'ahead (default; also the spec\'s `frame_words`, env SCENE_FRAME_WORDS); full = the 2.3.2 words')
        p.add_argument('--insert-move', dest='insert_move', choices=['hands', 'inserts', 'face'],
                       help='hands = the handheld drift of an insert, a top-down detail or a point of view goes to the hands and '
                       'the thing, also in a shot of hands at work (default; also the spec\'s `insert_move`, env '
                       'SCENE_INSERT_MOVE); inserts = the 2.4.1 rule (inserts only); face = the 2.4.0 words')
        p.add_argument('--fight-shots', dest='fight_shots', choices=['live', '2.4.1'],
                       help='live = fight shots keep the key event 1.0 s before the cut (the peak 1.5 s) and the look before '
                       'the blow 0.3 s after it, a close blow frames the one it lands on, a fall or crash asks no task '
                       '(default; also the spec\'s `fight_shots`, env SCENE_FIGHT_SHOTS); 2.4.1 = the 2.4.1 prompts')
        p.add_argument('--close-word', dest='close_word', choices=['jinjing', 'texie'],
                       help='the Chinese word of the size close: jinjing = 近景 (default; also the spec\'s `close_word`, env '
                       'SCENE_CLOSE_WORD); texie = 特写 (the fight skill writes it)')
        p.add_argument('--blow-swing', dest='blow_swing', choices=['after', 'at'],
                       help='after = the view swings with a blow 0.2 s after the contact (default; also the spec\'s '
                       '`blow_swing`, env SCENE_BLOW_SWING; writer v2 only); at = the 2.4.2 words, at the contact second')
        if name == 'build':
            p.add_argument('--fresh', action='store_true', help='ignore the previous choices')
        if name in ('reroll', 'freeze'):
            p.add_argument('--shot', required=True)
    fp = sp.add_parser('film')
    fp.add_argument('mode', choices=['build', 'check'])
    fp.add_argument('folder')
    fp.add_argument('--part', action='append')
    fp.add_argument('--lang', choices=['en', 'zh'], help='the prompt language: zh by default, en on request')
    fp.add_argument('--out')
    fp.add_argument('--verbose', action='store_true', help='print every CHECK of every part')
    fp.add_argument('--fresh', action='store_true', help='ignore the previous choices of every part')
    fp.add_argument('--have', help='a file listing the made pictures (tags or sheet names)')
    fp.add_argument('--user-lang', dest='user_lang', default='en', help='the language of the shot lists (en)')
    fp.add_argument('--layout', choices=['A', 'B'], help='A = the SHOT LIST in the head (default), B = the label row opens each shot')
    fp.add_argument('--speech', choices=['v1', 'v2'], help='v2 = spoken-line delivery v2 (also env SCENE_SPEECH=v2)')
    fp.add_argument('--camera', choices=['v1', 'v2'], help='v2 = one carried move per shot (also env SCENE_CAMERA=v2)')
    fp.add_argument('--writer', choices=['v2', 'classic'], help='v2 = the five-part prompt (default); classic = the 1.x block layout')
    fp.add_argument('--geometry', choices=['on', 'off'], help='on = the frame geometry (default); off = the 2.2.0 cast lines, '
                    'thirds and set-ups')
    fp.add_argument('--frame-words', dest='frame_words', choices=['full', 'plain'],
                    help='plain = the 2.4.0 frame words (default); full = the 2.3.2 thirds, stops at a second, mechanics and sun')
    fp.add_argument('--insert-move', dest='insert_move', choices=['hands', 'inserts', 'face'],
                    help='hands = an insert drifts to the hands and the thing (default); inserts = the 2.4.1 rule; face = '
                    'the 2.4.0 words')
    fp.add_argument('--fight-shots', dest='fight_shots', choices=['live', '2.4.1'],
                    help='live = the 2.4.2 fight shots (default); 2.4.1 = the 2.4.1 prompts')
    fp.add_argument('--close-word', dest='close_word', choices=['jinjing', 'texie'],
                    help='jinjing = 近景 for the size close (default); texie = 特写')
    fp.add_argument('--blow-swing', dest='blow_swing', choices=['after', 'at'],
                    help='after = the view swings 0.2 s after a blow lands (default); at = the 2.4.2 words')
    stp = sp.add_parser('set', help='edit fields of a spec, acting file or bible in place: set FILE PATH VALUE [PATH VALUE ...]')
    stp.add_argument('file')
    stp.add_argument('pairs', nargs='*', help='PATH VALUE pairs; PATH like beats[0].force.view or people["@a"].want; VALUE is JSON, else text')
    stp.add_argument('--unset', action='append', help='remove the field at PATH (repeatable)')
    sp.add_parser('schema', help='print the input schema of the spec and the bible')
    vp = sp.add_parser('verify-echo', help='compare the server echo of a prompt with <id>.payload.json')
    vp.add_argument('payload', help='<id>.payload.json, or the bundle id')
    vp.add_argument('echo')
    vp.add_argument('--out', help='the folder an id is looked up in (out/ by default)')
    dp = sp.add_parser('deliver', help='copy the latest bundle to <id>.final.*')
    dp.add_argument('spec')
    dp.add_argument('--lang', choices=['en', 'zh'])
    dp.add_argument('--out')
    dp.add_argument('--allow-stale', action='store_true',
                    help='deliver the latest bundle though the spec changed after it or the last build was blocked')
    a = ap.parse_args(argv)
    global REPORT_FULL
    if getattr(a, 'verbose', False):
        REPORT_FULL = True
    if 'v2' in (getattr(a, 'speech', None), getattr(a, 'camera', None)):
        r6_load()
    R6.set_switch('speech', getattr(a, 'speech', None))
    R6.set_switch('camera', getattr(a, 'camera', None))
    if a.cmd == 'build':
        return cmd_build(a)
    if a.cmd == 'show':
        return cmd_build(a, show_only=True)
    if a.cmd == 'reroll':
        return cmd_reroll(a)
    if a.cmd == 'freeze':
        return cmd_freeze(a)
    if a.cmd == 'film':
        return cmd_film(a)
    if a.cmd == 'schema':
        return cmd_schema(a)
    if a.cmd == 'set':
        return cmd_set(a)
    if a.cmd == 'deliver':
        return cmd_deliver(a)
    if a.cmd == 'verify-echo':
        return cmd_verify_echo(a)
    ap.print_help()
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except TemplateError as e:
        print('scene: HARD ERROR (L01) %s; no prompt written.' % e)
        sys.exit(3)
