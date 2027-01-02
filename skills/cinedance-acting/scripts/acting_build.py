#!/usr/bin/env python3
"""Builds the acting of one scene from a compact acting spec (standard library only).

    python3 -I scripts/acting_build.py scene.json                # Form A (JSON) and Form B (text) on stdout
    python3 -I scripts/acting_build.py scene.json --form a       # Form A only: paste it into the video spec
    python3 -I scripts/acting_build.py scene.json --form b [--lang zh]
    python3 -I scripts/acting_build.py scene.json --out DIR      # DIR/<id>.form_a.json and DIR/<id>.form_b.txt
    python3 -I scripts/acting_build.py scene.json --check        # the FIXES only

Version 2.1.0. Exit 0 = clean. Exit 2 = FIXES, printed one per line like a lint ("FIX A-COLOUR beats[2] say[0]: ..."), and nothing
is written; or a spec that does not parse.

cd 1.2.6: run alone, the builder reads the same switch as the scene engine: `rewrite` in the spec, else the environment's
SCENE_REWRITE, else `rewrite` in cinedance-scene/scripts/engine_defaults.json ("advise" as shipped), else "fix". Under
"advise" a rule of craft (every code but A-LINE and A-LANG, which mean a field could not be read) prints as
"ADVICE A-… where: …" on stderr, the acting is built as written and the exit is 0. Under "fix" it is as above.

The compact spec (every text is "en", ["en", "zh"] or {"en", "zh"}; a timed act is [t, "en", "zh"], printed as
"at 21s ..." / "21秒时..."; a field given in English only stays English only):
  id, speech ("English"), speech_zh ("英语"), sound (the sound bed, Form B), note (one more ACTING sentence, Form B)
  tone    2.1: "live" (the default: a reaction breaks the work off and the whole body answers at once) or "quiet" (a
          still scene: a reaction is a stop, half a second of stillness, one channel); a beat of type hit, fight,
          grab, struggle, confront or chase plays live in any scene. Compact-only: Form A never carries it.
          react.body (2.1): how the body answers in a live reaction.
  people  {"@a": {"want", "hides", "tell": [t, en, zh], "voice" (Form B's ACTING line; Form A people.@a.voice),
                 "task": {"against", "tactic", "eyes", "inner"}}}   2.0: a person with a `want` needs a `task` with a
          `tactic` (the business the hands carry through the scene) and `eyes`; `hides` is a fact, never a feeling;
          the tell is placed as the `leak` of the beat that holds its second (with "who" and the owner's @tag when that beat is someone else's; a second tell in
          one beat moves to the nearest beat with room, NOTE)
  props   the Form A props (a "name" per prop is for Form B only)
  beats   [{type, who, to, with, t, thing, peak, key, force, do, against, face, sfx, end, wants,
            pair: ["X over Y", "用X压住Y"]   2.0: a note for the writer only; it is never printed (a NOTE says so)
            by: [t, en, zh], why,           the tactic act and its cause
            turn: {t, pair, cause, by},      a turn's pair opens `turn.cause`
            say: [{who, line, t, act, colour, shape, cause, zh}] (or one such object)   the delivery = act + ONE live colour + ONE vocal shape + the cause
                 ("admits it" + "wearily" + "to her back"); zh is the whole Chinese delivery; or {who, line, t, how}
            leak, lands: [t, en, zh], listens: {who, wants, by: [t, en, zh]},
            shot: the Form B shot heading ("medium, three-quarter on Owen")}]
  2.1 frames: the peak plays close-up or extreme close-up ("close" / "tight") with a face angle (no force and no size in
          `shot` -> Form A gets {"size": "close"} and the angle of force or the heading, else "three_quarter", NOTE; a
          right size with no angle gets the heading's angle, else "three_quarter", NOTE; never on a fight beat); 30 % of the shots or more chest-up or closer (A-CLOSE); the builder never adds a
          "medium". The camera is the scene engine's (handheld and alive by default there); nothing here holds it.
"""
import json
import os
import re
import sys

COLOURS = {'warmly': '温暖地', 'sharply': '尖锐地', 'wearily': '疲惫地', 'briskly': '干脆地', 'urgently': '急切地',
           'nervously': '紧张地'}
FLAT_COLOURS = ('lightly', 'gently', 'plainly')
SMILE_COLOURS = ('brightly', 'cheerfully', 'teasingly')
ZH_FLAT = ('轻快地', '温和地', '直白地')
ZH_SMILE_COLOUR = re.compile(r'欢快|俏皮|逗')
JOIN_WORDS = {'to', 'while', 'as', 'into', 'toward', 'towards', 'at', 'across', 'over', 'under', 'from', 'with', 'before',
              'after', 'through', 'behind', 'beside', 'when', 'on'}
DAMP = re.compile(r'\b(?:flat|level|even|monotone|low|quiet|quietly|soft|softly|calm|calmly|slow|slowly|unhurried|cold|coldly|'
                  r'dry|dryly|every word clear|word by word|every word|never raised)\b', re.I)
ZH_DAMP = re.compile(r'轻声|低声|小声|很轻|平平|平静|平稳|平淡|缓慢|慢慢|冷冷|冷淡|干巴巴|淡淡|一字一顿|字字|每个字|从不抬高')
ZH_COLOUR_ANY = re.compile(r'温暖地|轻快地|尖锐地|疲惫地|温和地|干脆地|直白地|急切地|紧张地')
NEG = re.compile(r"\b(?:not|no|never|without|nothing|nobody|none|cannot)\b|n't\b", re.I)
SIMILE = re.compile(r'\b(?:like a|like an|as if|as though)\b', re.I)
FIRST = re.compile(r"(?<![\w@])(?:I|I'm|I'll|I've|me|my|mine|myself|we|our|us)(?![\w'])")
CREW = re.compile(r'\b(?:camera|lens|crew|tripod|drone|operator)\b', re.I)
# 21.11: a look's target outside the shot is named by the person or thing and its place, never by the frame (the scene
# engine writes the frame and the sides and forbids frame words in `do`): "off frame", "frame left", "the right edge of
# the frame"; a door frame or a window frame passes
FRAME_EDGE = re.compile(r"\boff[- ](?:frame|screen|camera)\b|\bout of (?:the )?(?:frame|shot|picture)\b|"
                        r"\b(?:frame|screen|camera)[- ](?:left|right)\b(?!\s+of\b)|"
                        r"\b(?:left|right|top|bottom|near|far)\s+(?:edge|side)\s+of\s+(?:the\s+)?(?:frame|screen|shot|picture)\b|"
                        r"\b(?:the\s+)?(?:frame|screen)(?:'s)?\s+(?:edge|side)\b|\bedge of (?:the )?(?:frame|screen|shot|picture)\b|"
                        r"\b(?:into|past|beyond)\s+(?:the\s+)?(?:frame|shot)\b(?!\s+(?:of|glass)\b)|"
                        # 2.1: a third of the frame is the scene engine's layout, never the acting's
                        r"\b(?:left|right|centre|center|middle|outer|inner)?\s*thirds?\s+of\s+(?:the\s+)?(?:frame|screen|shot|picture)\b(?!\s+glass)", re.I)
ZH_FRAME_EDGE = re.compile(r'画外(?!音)|画面外|出画|入画|镜头外|画面(?:的)?(?:左|右|上|下)?(?:边缘|边上|一侧)|画面(?:左|右)侧|'
                           r'画面[^，；。]{0,6}三分之一')     # 2.1: thirds are the engine's layout
GRIN = re.compile(r'\b(?:grin\w*|smirk\w*|mugg\w*)\b', re.I)
SMILE = re.compile(r'\b(?:smil\w*|grin\w*|laugh\w*|smirk\w*|chuckl\w*|giggl\w*|amused|teasing|funny)\b', re.I)
WET_NEAR_EYE = re.compile(r'\b(?:wet|glassy|moist|shin\w+|glisten\w*|watery)\b[^\w,;.]+(?:\w+[^\w,;.]+){0,5}?(?:eyes?|lids?)\b|'
                          r'\b(?:eyes?|lids?)\b\W+(?:\w+\W+){0,3}?(?:wet|glassy|moist|shin\w+|glisten\w*|watery)\b', re.I)
TEAR = re.compile(r'\btears?\b', re.I)
SOB = re.compile(r'\bsob\w*', re.I)
PAIR_TOP = re.compile(r'^(?:with )?(?:amusement|delight|fondness|glee|mirth|joy|affection|amused|teasing)\b', re.I)
PAIR_EN = re.compile(r'^[a-z][\w\s-]* over [\w\s-]+$', re.I)
ZH_NEG = re.compile(r'(?<!会)不(?!锈钢)|没|别(?!人|处|的)|无|未(?!来)')
ZH_SIMILE = re.compile(r'像|好像|仿佛|似的|如同')
ZH_FIRST = re.compile(r'我')
ZH_SMILE = re.compile(r'笑|咧嘴|逗')
ZH_CREW = re.compile(r'摄影机|镜头|相机|机位|无人机')
ZH_WET = re.compile(r'(?:湿|泪光|水汪汪|闪|亮晶晶|发亮|发光|晶莹)[^，；。]{0,4}眼|眼[^，；。]{0,4}(?:湿|泪光|水汪汪|闪|亮晶晶|发亮|发光|晶莹)')
ZH_PAIR_PLAYS = re.compile(r'^用.+压住.+')
ZH_PAIR_TOP = re.compile(r'^用(?:开心|喜悦|欢喜|愉快|宠溺|逗趣|好笑|乐)')
CJK = re.compile('[㐀-鿿]')
SEC_EN = re.compile(r'\bat (\d+(?:\.\d+)?)\s?s\b')
SEC_ZH = re.compile(r'(\d+(?:\.\d+)?)秒时')
LEAD_T = re.compile(r'^at (\d+(?:\.\d+)?)\s?s\b\s*')
TAG = re.compile(r'@\w+')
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
# the vocal shape of a delivery: where the pitch, stress, breath or tempo moves (1.7; trailing off, wavering, fading 1.7.1)
SHAPE_EN = re.compile(r'\b(?:drop\w*|fall\w*|ris(?:e|es|ing)|lift\w*|climb\w*|crack\w*|break\w*|catch\w*|caught|hard on|'
                      r'lean\w* hard|lean\w* on|stress\w*|press\w* on|pause\w*|a beat before|too fast|rush\w*|tumbl\w*|'
                      r'swallow\w*|trembl\w*|shak\w*|wobbl\w*|tighten\w*|thin\w* out|snap\w*|bursts?|'
                      r'trail\w*|waver\w*|quaver\w*|falter\w*|fad(?:e|es|ed|ing)|dies? away|dying away|hitch\w*|'
                      r'cut\w* off|cut short|bit(?:e|es|ing|ten)? off|drawn out|draw\w* out|stretch\w* out|clipp\w*)\b', re.I)
ZH_SHAPE = re.compile(r'落|扬|裂|颤|卡|重音|压在|停顿|顿了|快了|咽|抖|往上|往下|发紧|哽|冲出|'
                      r'断在|断掉|断了|半截|拖长|拖着|发虚|发飘|渐弱|弱下去|走调|变调|破音|结巴')
# a hand or a prop over the mouth or the face (1.7: a laugh that hides behind it never reads)
COVER = re.compile(r'\b(?:cover\w*|hid\w*|behind)\b[^.;]{0,25}?\b(?:mouth|face)\b|'
                   r'\b(?:hand|hands|tissue|napkin|sleeve|palm|fingers|fist)\b[^.;]{0,15}?\b(?:over|to|against|across)\b[^.;]{0,12}?\b(?:mouth|face)\b', re.I)
ZH_COVER = re.compile(r'捂[住着]?了?(?:嘴|脸)|挡住了?(?:嘴|脸)|遮住了?(?:嘴|脸)|按在嘴上|贴在嘴上')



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
    if any(x in text for x in REACT_TAILS) and ':' in text.split(';')[0]:
        text = text.split(';')[0].split(':', 1)[1]      # a reaction: what stops, never its cue (1.9.0; 2.1 the live tail)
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


def hand_act(text):
    """a hand or prop act (a face part that lifts or drops is a face event, 1.7; the object decides, 1.7.1)."""
    return act_kind(text) == 'hand'


# ------------------------------------------------------------------ word rules in context (1.7.1)

# a damping word counts in the delivery's act, colour and shape, and in a bible voice; in the business only when it
# names the voice ("in a low voice"), never "her hands flat on the counter", "bent low", "the cold coffee", "even now"
VOICE_NOUN = r'(?:voice|tone|register|pitch|murmur|delivery)'
VOICE_DAMP = re.compile(r'\b(?:quietly|softly|calmly|coldly|dryly|drily|flatly|evenly|monotone|unhurried|never raised|'
                        r'word by word|every word clear|every word)\b|'
                        r'\b(?:flat|level|even|low|quiet|soft|calm|slow|cold|dry)\b(?:,?\s+(?:and\s+)?\w+){0,2}?,?\s+' + VOICE_NOUN + r'\b|'
                        r'\b' + VOICE_NOUN + r'\b\s+(?:\w+\s+){0,2}?(?:flat|level|even|low|quiet|soft|calm|slow|cold|dry)\b', re.I)
FILM_CREW = re.compile(r'\b(?:film|camera|sound|lighting|production|movie|shooting|video|tv)\s+crew\b', re.I)
SOUND_DRONE = re.compile(r'\bdrone\s+of\b|\b(?:low|deep|steady|constant|dull|distant|faint|engine|engines|motor|electric)\s+drone\b', re.I)
PROP_CAMERA = re.compile(r"\b(?:her|his|their|its|my|your|a|an|[\w@]+'s)\s+(?:[\w-]+\s+){0,2}?camera\b|"
                         r"\b(?:lowers?|raises?|lifts?|holds?|sets?|puts?|takes?|picks? up|hands?|drops?|grips?|points?|aims?|"
                         r"swings?|brings?|checks?|clutches|cradles?|wipes?|focuses|clicks?|snaps?|shoulders?|slings?)\s+"
                         r"(?:(?:up|down)\s+)?the\s+(?:[\w-]+\s+)?camera\b|"
                         r"\bcamera\s+(?:strap|bag|screen|body|flash|shutter|case)\b", re.I)
EYE_WORD = r"(?:eyes?|eyelids?|lids?|lashes|gaze|iris(?:es)?|pupils?)"
NEAR_EYE_LIGHT = re.compile(r'\b(?:glint\w*|glow\w*|sparkl\w*|blazing)\b\W+(?:\w+\W+){0,3}?' + EYE_WORD + r'\b|'
                            r'\b' + EYE_WORD + r'\b\W+(?:\w+\W+){0,3}?(?:glint\w*|glow\w*|sparkl\w*|blazing)\b', re.I)
ALWAYS_EYE_LIGHT = re.compile(r'catch\s?lights?|\bin each eye|\bwhites\b|visible breath', re.I)
TEAR_VERB_NEXT = {'the', 'a', 'an', 'his', 'her', 'their', 'its', 'it', 'them', 'this', 'that', 'open', 'off', 'apart', 'away',
                  'out', 'loose', 'free', 'into', 'through', 'across'}
TEAR_NOUN_PREV = {'her', 'his', 'their', 'its', 'the', 'a', 'one', 'of', 'with', 'no', 'two', 'in', 'into', 'through', 'without',
                  'fresh', 'hot', 'silent', 'sudden', 'first', 'single', 'more'}
# Chinese words whose 不 / 没 / 无 / 别 is no negation: idioms, nouns, the 别 of farewell and difference, the 没 of sinking
ZH_NOT_NEG = re.compile(r'没关系|没命|没收|无所谓|完美无缺|面无表情|无名指|无数|未婚夫|未婚妻|不安|特别|道别|告别|分别|离别|区别|差别|级别|'
                        r'类别|性别|个别|识别|辨别|永别|送别|诀别|惜别|淹没|埋没|沉没|出没|隐没|'
                        # 1.9.0: words whose 不 / 无 says what is there (the radio, methodical, flawless, perfectly still, word
                        # for word, quite a few, whatever, nonstop, now and then)
                        r'无线电|无线|有条不紊|完美无瑕|一丝不动|纹丝不动|一动不动|一字不差|一字不漏|不少|不管|无论|不停|不断|不时|'
                        r'不久|无比|无限|不止|不仅|'
                        # 2.1: the 别 of a pin and of pinning ("别针", "把徽章别在胸前", "别着一枚胸针") is no negation
                        r'别针|别(?:在|上|到)(?=(?:他|她|它|自己)?的?(?:胸前|胸口|衣领|领口|翻领|衣襟|前襟|帽子|帽檐|头发|发间|袖口|'
                        r'口袋|外套|衬衫|裙子|大衣|围巾|上衣|领子|书包))|泣不成声|'
                        r'别着(?=(?:一|两|那|这|几)?[枚根个只])')
QUOTED = re.compile(r"(?<![\w'])['‘\"“]([^'’\"”{}\n]{1,60}?)['’\"”](?![\w])")
QUOTED_APOS = re.compile(r"(?<![\w'])['‘]((?:[^'’\n{}]|['’](?=\w)){1,60}?)['’](?![\w])")
ZH_QUOTED = re.compile(r'[“"「‘]([^”"」’{}\n]{1,60}?)[”"」’]')


def crew_word(en):
    """the first film-crew word: the film's own device ("the camera", "lens", "operator", "tripod", a drone that flies) or
    its crew; a crew of thieves or sailors, the drone of an engine and a camera the story holds pass."""
    for m in CREW.finditer(en):
        w = m.group(0).lower()
        if w == 'crew' and not FILM_CREW.search(en[max(0, m.start() - 12):m.end()]):
            continue
        if w == 'drone' and any(x.start() <= m.start() < x.end() for x in SOUND_DRONE.finditer(en)):
            continue
        if w == 'camera' and any(x.start() <= m.start() < x.end() for x in PROP_CAMERA.finditer(en)):
            continue
        return m.group(0)
    return None


def eye_light_word(en):
    """a light or glow word at the eyes ("sparkling water" passes); catch lights, the whites, visible breath anywhere."""
    m = ALWAYS_EYE_LIGHT.search(en) or NEAR_EYE_LIGHT.search(en)
    if not m:
        return None
    w = re.search(r'catch\s?lights?|in each eye|whites|visible breath|glint\w*|glow\w*|sparkl\w*|blazing', m.group(0), re.I)
    return w.group(0) if w else m.group(0)


def tear_word(en):
    """"tear" or "tears" as crying ("her tears", "tears run"), not the verb ("tears the letter in half")."""
    for m in TEAR.finditer(en):
        nxt = re.match(r"\s+(@\w+|[\w']+)(?:\s+([\w']+))?", en[m.end():])
        prv = re.search(r"([\w'@]+)\W*$", en[:m.start()])
        nw = nxt.group(1).lower() if nxt else ''
        pw = prv.group(1).lower() if prv else ''
        verb = nw in TEAR_VERB_NEXT or nw.startswith('@') or (nw == 'up' and nxt.group(2) and nxt.group(2).lower() in TEAR_VERB_NEXT)
        if verb and pw not in TEAR_NOUN_PREV and not pw.endswith("'s"):
            continue
        return m.group(0)
    return None


def zh_neg_word(zh):
    """a Chinese negation, the idioms and words of ZH_NOT_NEG set aside."""
    m = ZH_NEG.search(ZH_NOT_NEG.sub('·', zh))
    return m.group(0) if m else None


def unquote_lines(text, lines, zh=False):
    """a quoted word or phrase that is a word of the scene's lines ("leaning hard on 'No'") is the line's own word: it
    leaves the text before the negation and first-person checks."""
    def keep(m):
        inner = re.sub(r"[^\w\s']", ' ', m.group(1)).strip().lower()
        if inner and any(re.search(r"(?<![\w'])%s(?![\w'])" % re.escape(inner), ln) for ln in lines):
            return '{}'
        return m.group(0)
    if not zh:                                         # 2.0: a quoted contraction of the line ("cracking on 'can't'")
        text = QUOTED_APOS.sub(keep, text)
    return (ZH_QUOTED if zh else QUOTED).sub(keep, text)


# a hearer who cannot react on screen: asleep, out cold, gone, on the other end of a phone or a recording, a crowd
CANNOT_REACT = re.compile(r'\b(?:asleep|sleeping|sleeps|unconscious|in a coma|comatose|sedated|passed out|out cold|dead|lifeless|'
                          r'voicemail|answering machine)\b', re.I)
ZH_CANNOT_REACT = re.compile(r'睡着|熟睡|沉睡|睡梦|昏迷|昏睡|去世|语音信箱|留言')
EYES_SHUT_LYING = re.compile(r'\b(?:eyes closed|eyes shut)\b', re.I)
REMOTE_LINE = re.compile(r'\b(?:into the (?:phone|radio|intercom|receiver)|on the phone|over the (?:phone|radio)|voicemail|'
                         r'answering machine)\b', re.I)
GROUP_TAG = re.compile(r'(?<![a-z])(?:crowd|audience|passers|passersby|onlookers|congregation|jury|jurors|class|guests|panel|team|squad)s?(?![a-z])', re.I)


def director_size(fo, want):
    """a size forced with no face angle (or with an angle that is no face angle) is the director's frame, for a reason the
    builder cannot see: it stays, with a NOTE. A face angle with the wrong size, or no size at all, stays a FIX."""
    size, ang = fo.get('size'), fo.get('angle')
    if size is None or ang in FACE_ANGLES:
        return False
    return size not in want or ang is not None


def delivery_damp(src, he):
    """the damping word of a delivery: any in its act, colour and shape; in the cause or business only one that names
    the voice ("in a low voice"), never "her hands flat on the counter" or "the cold coffee"."""
    if isinstance(src, dict) and 'colour' in src and 'how' not in src:
        en = (lambda v: v[0] if isinstance(v, list) and v else (E(v) or ''))
        strict = ' '.join(str(en(src.get(k))) for k in ('act', 'colour', 'shape'))
        m = DAMP.search(strict) or VOICE_DAMP.search(str(en(src.get('cause'))))
        return m.group(0) if m else None
    he = he or ''
    m = re.search(r'\b(?:%s)\b' % '|'.join(COLOURS), he, re.I)
    strict, rest = ([he[:m.end()]], he[m.end():]) if m else ([], he)
    loose = []
    for seg in rest.split(','):
        (strict if SHAPE_EN.search(seg) else loose).append(seg)
    # 2.0: "slow, weighted delivery"; a segment that is only a damping word ("urgently, slowly, ...") damps too
    bare = next((x.strip() for x in loose if re.fullmatch(r'\s*(?:%s)\s*' % DAMP.pattern, x, re.I)), None)
    m = DAMP.search(' , '.join(strict)) or VOICE_DAMP.search(', '.join(x.strip() for x in loose))
    if not m and bare:
        return bare
    return m.group(0) if m else None


def cannot_react(spec, fa, hearer, spk, how):
    """a line whose hearer cannot be seen reacting: nobody else in the scene (a monologue, a voicemail, a crowd), a group,
    a hearer asleep or out cold in the scene's own words, or a line into a phone."""
    if not hearer:
        others = set((spec.get('people') or {}).keys())
        for b in fa['beats']:
            others |= {b.get('who'), b.get('to')}
        return not (others - {spk, None})
    if GROUP_TAG.search(hearer) or REMOTE_LINE.search(E(how) or ''):
        return True
    for b in fa['beats']:
        for k in ('do', 'face'):
            for txt in (E(b.get(k)) or '', Z(b.get(k)) or ''):
                for cl in re.split(r'[;；.。]', txt):
                    if hearer not in cl:
                        continue
                    if CANNOT_REACT.search(cl) or ZH_CANNOT_REACT.search(cl) or \
                            (EYES_SHUT_LYING.search(cl) and re.search(r'\b(?:lies|lying|bed)\b', cl)) or \
                            (re.search(r'闭着眼|合着眼', cl) and re.search(r'躺', cl)):
                        return True
    return False

FACE_SIZES = ('chest', 'close', 'tight')
FACE_ANGLES = ('three_quarter', 'ots', 'deep_34', 'frontal')
# 2.1 (the before/after review, 22.11): the peak plays close-up or extreme close-up; 30 % of the shots or more
# chest-up or closer; the builder adds a face angle (never a size smaller than close) where it fills a frame
PEAK_SIZES = ('close', 'tight')
DEFAULT_ANGLE = 'three_quarter'
CLOSE_SHARE = 0.3
TONES = ('live', 'quiet')
LIVE_TYPES = ('hit', 'fight', 'grab', 'struggle', 'confront', 'chase')
# the tail a reaction prints with: quiet = the stop (1.8.0-2.0), live = the body answering at once (2.1)
STOP_TAIL = 'that stop is the whole reaction'
LIVE_TAIL = 'the body answers it'
GENERIC_BODY = ('the breath, the shoulders, the weight', '呼吸、肩膀、重心')
REACT_TAILS = (STOP_TAIL, LIVE_TAIL)
BEAT_KEYS = ('type', 'who', 'to', 'with', 't', 'peak', 'key', 'thing', 'do', 'against', 'by', 'why', 'turn', 'say', 'leak',
             'lands', 'listens', 'face', 'sfx', 'end', 'force')
COMPACT_BEAT = set(BEAT_KEYS) | {'pair', 'shot', 'wants', 'react'}
COMPACT_TOP = {'id', 'speech', 'speech_zh', 'sound', 'note', 'people', 'props', 'beats', 'title', 'direction', 'tone', 'rewrite', 'quick'}
TASK_KEYS = ('against', 'tactic', 'eyes', 'inner')     # 1.8.0: the acting task, printed in place of the pair label
# 1.8.0: a literal face or a feeling label plays as theatre; people reacting together plays as a chorus
LITERAL = re.compile(r'\b(?:eyes\s+(?:widen|go\s+wide|fly\s+open|bulge)\w*|wide-eyed|jaws?\s+(?:drop|fall)s?|mouths?\s+(?:fall|drop)s?\s+open|'
                     r'gasps?|gasping|brows?\s+(?:shoot|fly|jump)\s+up|brows\s+jump|eyebrows\s+(?:shoot|fly|jump)\s+up|face\s+(?:falls|drops|lights\s+up)|'
                     r'lids?\s+peel\s+back|upper\s+lids?\s+(?:raised|rise|raise)\s+high|flash(?:es)?\s+across|crosses\s+(?:his|her|their)\s+face|'
                     r'for\s+a\s+(?:quarter|split)[- ]second|'
                     r'lights\s+up\s+with|beams|bursts?\s+into\s+tears|in\s+shock|shocked|stunned|horrified|terrified|astonished|'
                     r'amazed|surprised|furious|enraged|devastated|heartbroken|overjoyed)\b', re.I)
ZH_LITERAL = re.compile(r'瞪大(?:了)?(?:双)?眼|睁大(?:了)?(?:双)?眼|目瞪口呆|张大(?:了)?嘴|倒吸一口(?:凉)?气|大吃一惊|震惊|惊恐|惊呆|惊讶|大惊失色|'
                        r'面如死灰|喜出望外|勃然大怒|泣不成声|嚎啕大哭')
# 2.1: the open peak (22.11): in the peak beat only, tears and bursting into tears pass
OPEN_PEAK_OK = re.compile(r'bursts?\s+into\s+tears', re.I)
ZH_OPEN_PEAK_OK = re.compile(r'泣不成声|嚎啕大哭')
UNISON = re.compile(r'\b(?:every\s+(?:head|face|eye|one|body)\s+(?:turns?|looks?|stops?|freezes?)|everyone\s+(?:turns?|looks?|stops?|'
                    r'freezes?|gasps?|falls\s+silent)|all\s+(?:heads|eyes|faces)\s+(?:turn|go)|all\s+of\s+them\s+(?:turn|look|stop|freeze)|'
                    r'the\s+whole\s+(?:crowd|room|market|hall|table|street|square)\s+(?:turns?|gasps?|freezes?|falls\s+silent|goes\s+quiet|'
                    r'stops)|in\s+unison|as\s+one|(?:turn|look|stop|freez|gasp|react|nod|laugh)\w*\s+(?:all\s+)?together|together\s+(?:they|all))\b', re.I)
ZH_UNISON = re.compile(r'所有人(?:都)?(?:转头|回头|看向|停下|愣住|安静)|全场(?:都)?(?:安静|愣住|转头)|众人(?:齐刷刷|一齐|同时)|齐刷刷|异口同声|'
                       r'同时转头|一齐转头|同时停下')
# 2.0: feeling labels the 1.9 list let through ("sad", "guilty", "scared", "tense", "menacing", "emotional", "dramatic"):
# a feeling written as a word plays as theatre or a dead face (our render tests); the live colours of a delivery are no labels
LABEL = re.compile(r'\b(?:sad|sadly|sadness|unhappy|guilty|guiltily|guilt|upset|emotional|emotionally|dramatic|dramatically|'
                   r'menacing|menacingly|menace|threatening|threateningly|scared|afraid|frightened|fearful|fearfully|anxious|'
                   r'anxiously|anxiety|worried|nervous|tense|tensely|angry|angrily|anger|rage|irritated|annoyed|frustrated|'
                   r'happy|happily|joyful|joyfully|joy|glad|delighted|excited|excitedly|thrilled|sorrow|sorrowful|grief|'
                   r'grieving|ashamed|shame|embarrassed|jealous|jealousy|lonely|loneliness|desperate|desperately|despair|'
                   r'hopeless|hopeful|relieved|proud|pride|bitterly|contempt|contemptuous|disgusted|disgust|melancholy|'
                   r'tearful|panicked|panicky|panic|nostalgic|tenderly|lovingly|sinister|ominous|ominously|intense|'
                   r'intensely|heartbreak|mournful|mournfully|wistful|wistfully|smug|smugly|amused|amusement|teasing|funny|'
                   r'jaw set|set jaw)\b', re.I)
ZH_LABEL = re.compile(r'害怕|恐惧|悲伤|伤心|难过|愤怒|生气|焦虑|内疚|羞愧|尴尬|绝望|开心|高兴|快乐|激动|感动|心碎|嫉妒|孤独|失望|'
                      r'担心|担忧|恐慌|阴森|威胁地|紧张(?!地)')
# 2.0: the words of the method stay in the spec and out of the prompt (render tests: a paragraph with no want, tactic, task
# or beat beat the four-line template 87:77, posing faces 2 against 6); "a beat" as a pause is a method word too
METHOD = re.compile(r"\b(?:wants?|tactics?|tasks?)\b|\b(?:a|one|each|next|half a|another)\s+beat\b(?!\s+of)|"
                    r"\bbeats?\s+(?:later|before|after)\b", re.I)
ZH_METHOD = re.compile(r'任务|战术|节拍|一拍')
# 2.0: smile words print as grins in every field (render tests: 0 grins against 8); a laugh word only in the laugh beat
SMILE_WORD = re.compile(r'\b(?:smil\w*|grin(?:s|ned|ning)?|smirk\w*|mugg\w*)\b', re.I)
LAUGH = re.compile(r'\b(?:laugh\w*|chuckl\w*|giggl\w*)\b', re.I)
ZH_SMILE_WORD = re.compile(r'微笑|笑容|咧嘴|坏笑|冷笑|笑意|笑着|笑了笑|一笑|逗(?!留|号)')
# 21.11: a joke is no laugh (玩笑, 笑话, 可笑, 取笑, 嘲笑, 见笑, 笑柄), the same rule as the scene engine
ZH_LAUGH = re.compile(r'(?<!玩)(?<!可)(?<!取)(?<!嘲)(?<!见)笑(?!话|柄)')
# 2.0: the word "blink" calls blinks: one in the whole scene (a confirmed render fail)
BLINK = re.compile(r'\b(?:blink\w*|unblinking)\b', re.I)
ZH_BLINK = re.compile(r'眨眼|眨了')
# 2.0: a face event plays only where the face is seen (render tests): the eyes, brows, lids, a blink or a swallow chest-up
# or closer; the mouth, lips, jaw or chin and an upward look only in a close-up
FACE_PART = r"(?:eyes?|gaze|brows?|eyebrows?|lids?|eyelids?|lashes|mouth|lips?|jaw|chin|nostrils?|teeth|mouth\s+corners?)"
FACE_SUBJ = re.compile(r"^(?:then\s+|and\s+)?(?:@\w+'s|his|her|their|its|the|one)\s+(?:(?:left|right|upper|lower|inner|outer|near|far|"
                       r"two)\s+)?" + FACE_PART + r"\b", re.I)
FACE_VERB = re.compile(r"\b(?:blinks?|blinking|swallows?|swallowing|frowns?|winces?|squints?|looks?\s+(?:up|down|away)|glances?|"
                       r"(?:closes?|shuts?|narrows?|opens?)\s+"
                       r"(?:his|her|their|@\w+'s)\s+eyes)\b", re.I)
MOUTH_RE = re.compile(r'\b(?:mouth|lips?|jaw|chin|teeth)\b', re.I)
UPWARD = re.compile(r'\b(?:looks?\s+up|glances?\s+up|upward|eyes?\s+(?:go|goes|lift|lifts|rise|rises|come|comes|travel|travels)\s+up'
                    r'|eyes?\s+(?:lift|lifts|rise|rises))\b', re.I)
ZH_FACE = re.compile(r'眼睛|目光|眼神|眉|眼皮|眨眼|嘴|嘴唇|下巴|咽')
# 2.0 (an A/B where a direction pulled against the delivery lost): what the scene or the person's task asks
# for, against the colour of their lines
DIR_LIGHT = re.compile(r"\b(?:keeps? it (?:light|casual|easy|friendly|polite|calm|small)|plays? it (?:down|cool|light|small|easy)|"
                       r"lightly|casual(?:ly)?|offhand(?:edly)?|nonchalant(?:ly)?|as a joke|jok(?:es|ing)|small talk|breez\w*|"
                       r"politely|pleasantly|calmly|hides? it|hiding it|covers? it(?: up)?|as if (?:it were|it's) nothing)\b", re.I)
DIR_PRESS = re.compile(r"\b(?:(?:press(?:es|ing)?|push(?:es|ing)?)\s+(?:him|her|them|for|on (?:him|her|them))|demand\w*|insist\w*|hurr\w*|rush(?:es|ing)?|urgen\w*|"
                       r"orders? (?:him|her|them)|confront\w*|corner(?:s|ing)?|accus\w*|interrogat\w*)\b", re.I)
ZH_DIR_LIGHT = re.compile(r'轻描淡写|若无其事|装作没事|开玩笑|随口|轻松地|客客气气|客气地|不当回事')
ZH_DIR_PRESS = re.compile(r'逼问|紧逼|催促|命令|质问|步步紧逼|施压')
# 2.0: the scene engine's own test for a sentence in `against` (CHECK F-AGAINST), so both skills read it alike
AGAINST_CLAUSE_EN = re.compile(
    r"(?<![\w-])(?:is|are|was|were|isn't|aren't|wasn't|weren't|has|have|had|hasn't|haven't|(?<!the )does|doesn't|did|"
    r"didn't|don't|can't|cannot|could|couldn't|won't|would|wouldn't|must|should|shall)(?![\w-])"
    r"|^(?:he|she|they|it|i|we|you)(?:'[a-z]+)?\s+\w"
    r"|\b(?:want|need|trie|refuse|decide|seem|expect|mean|wish|hope|begin|start|plan)s\s+to\b"
    r"|\b(?:enjoy|keep|refuse|avoid|trie|begin|start|insist|love|hate|like)s\s+\w+ing\b", re.I)
AGAINST_REL_EN = re.compile(r"\s(?:who|whom|whose|which|that)\s", re.I)
SIZE_ORDER = {'insert': 0, 'wide': 1, 'full': 1, 'medium_wide': 1, 'medium': 2, 'chest': 3, 'close': 4, 'tight': 4}
SIZE_WORD = {'medium': 'medium', 'chest': 'chest-up', 'close': 'close-up', 'tight': 'extreme close-up', 'insert': 'insert',
             'wide': 'wide', 'full': 'full', 'medium_wide': 'medium-wide'}


class SpecError(Exception):
    pass


def fmt(t):
    """a second as written in a field: 3 -> "3", 6.5 -> "6.5"; a string stays as written."""
    if isinstance(t, str):
        return t
    t = float(t)
    return str(int(t)) if t.is_integer() else repr(t)


def bil(v, where):
    """(en, zh or None) from "en", ["en"], ["en", "zh"] or {"en", "zh"}."""
    if v is None:
        return None, None
    if isinstance(v, str):
        return v, None
    if isinstance(v, list) and 1 <= len(v) <= 2 and all(isinstance(x, str) for x in v):
        return v[0], (v[1] if len(v) == 2 else None)
    if isinstance(v, dict) and isinstance(v.get('en'), str) and set(v) <= {'en', 'zh'}:
        return v['en'], v.get('zh')
    raise SpecError('%s: a text is "en", ["en", "zh"] or {"en", "zh"}, got %s' % (where, json.dumps(v, ensure_ascii=False)[:80]))


def out(en, zh):
    return en if zh is None else {'en': en, 'zh': zh}


def timed(v, where):
    """(t, en, zh) from [t, "en", "zh"], {"t", "en", "zh"}, or a text that already opens with "at Ns"."""
    if isinstance(v, list) and v and isinstance(v[0], (int, float, str)) and not isinstance(v[0], bool) and len(v) in (2, 3) \
            and re.fullmatch(r'\d+(?:\.\d+)?', str(v[0])):
        en, zh = bil(v[1:], where)
        return v[0], en, zh
    if isinstance(v, dict) and 't' in v:
        en, zh = bil({k: x for k, x in v.items() if k in ('en', 'zh')}, where)
        return v['t'], en, zh
    en, zh = bil(v, where)
    m = LEAD_T.match(en or '')
    if not m:
        raise SpecError('%s: a timed act is [t, "en", "zh"] or a text that opens with "at Ns"' % where)
    return None, en, zh


def timed_out(t, en, zh):
    if t is None:
        return out(en, zh)
    s = fmt(t)
    zh_out = None if zh is None else '%s秒时%s%s' % (s, ' ' if zh.startswith('@') else '', zh)
    return out('at %ss %s' % (s, en), zh_out)


def tag_first(text, tag, zh=False):
    """a tell printed in someone else's beat names its owner: the first pronoun becomes the @tag ("her hand smooths" ->
    "@bianca's hand smooths", "她的手" -> "@bianca 的手"); with no pronoun the @tag opens it (1.7.1)."""
    if not text or tag in text:
        return text
    if zh:
        lead = re.match(r'^\d+(?:\.\d+)?秒时\s*', text)
        pre, body = (text[:lead.end()].rstrip(), text[lead.end():]) if lead else ('', text)
        m = re.search(r'(?<!其)(他们的|她们的|他的|她的|他们|她们|他|她)', body)
        if m:
            gap = ' ' if m.start() and not body[m.start() - 1].isspace() and body[m.start() - 1] not in '：，；、（' else ''
            body = body[:m.start()] + gap + ('%s 的' % tag if m.group(1).endswith('的') else '%s ' % tag) + body[m.end():]
        else:
            body = '%s %s' % (tag, body)
        return (pre + ' ' + body.strip()) if pre else body.strip()
    lead = re.match(r'^at \d+(?:\.\d+)?\s?s,?\s*', text)
    pre, body = (text[:lead.end()], text[lead.end():]) if lead else ('', text)
    m = re.search(r"\b(he|she|they|his|their|him|them|her)\b", body, re.I)
    if not m:
        return pre + '%s: %s' % (tag, body)
    w = m.group(1).lower()
    if w in ('his', 'their'):
        rep = tag + "'s"
    elif w == 'her':
        nx = re.match(r"\s+([a-z]+)", body[m.end():], re.I)
        rep = tag + "'s" if nx and nx.group(1).lower() not in STOPS and nx.group(1).lower() not in DETS else tag
    else:
        rep = tag
    return pre + body[:m.start()] + rep + body[m.end():]


def E(v):
    return v.get('en') if isinstance(v, dict) else v


def Z(v):
    return v.get('zh') if isinstance(v, dict) else None


def lead_t(v):
    m = LEAD_T.match(E(v) or '')
    return float(m.group(1)) if m else None


def words(line):
    """2.0: a Chinese or Japanese line counts about two characters a word (it was one word for the whole line)."""
    cjk = len(re.findall(r'[\u3040-\u30ff\u3400-\u9fff]', line or ''))
    rest = re.sub(r'[\u3040-\u30ff\u3400-\u9fff]', ' ', line or '')
    return len(re.findall(r"[\w']+", rest)) + (cjk + 1) // 2


def line_window(line):
    return max(1.5, words(line) / 2.5 + 0.5)


# ------------------------------------------------------------------ Form A

GENERIC_PARTS = (('the breath', '呼吸', r'\bbreath', '呼吸|气'), ('the shoulders', '肩膀', r'\bshoulders?\b', '肩'),
                 ('the weight', '重心', r'\bweight\b', '重心'))


def generic_body(stop_en, stop_zh):
    """2.1: the generic body list without the parts the stop already names ("her shoulders go still" -> "the breath,
    the weight"), so no body part prints twice in one reaction; (None, None) when nothing is left."""
    en, zh = [], []
    for pe, pz, re_en, re_zh in GENERIC_PARTS:
        if re.search(re_en, stop_en or '', re.I) or (stop_zh and re.search(re_zh, stop_zh)):
            continue
        en.append(pe)
        zh.append(pz)
    return (', '.join(en), '、'.join(zh)) if en else (None, None)


def beat_tone(spec, b):
    """2.1: 'quiet' only in a scene marked `tone: "quiet"`, and never on a beat of force (hit, fight, grab, struggle,
    confront, chase); else 'live'."""
    if (b.get('type') or '') in LIVE_TYPES:
        return 'live'
    return 'quiet' if (spec or {}).get('tone') == 'quiet' else 'live'


def react_out(r, b, w, tone='quiet', generic=True):
    """1.8.0: a reaction as a STOP: what stops (where the hands stop), the one channel that moves, a beat, then the next
    decision; printed as a timed act in `by` (or in `leak` with its owner when the beat already has a `by` or belongs to
    someone else). 2.1: that held stop is the quiet scene's (`tone: "quiet"`); in a live scene (the default) the work
    breaks off and the body answers at once: `body` names how (her breath catches, a step back); without it the first
    live reaction of the scene names "the breath, the shoulders, the weight" (generic=True) and the later ones only
    "the body answers it", so no body mechanics print twice; no held half-second."""
    if not isinstance(r, dict) or r.get('t') is None or not r.get('stops'):
        raise SpecError('%s.react: {who, t, cue, stops, eyes, then}: `t` and `stops` at least' % w)
    who = r.get('who') or b.get('who')
    t = float(r['t'])
    ce, cz = bil(r.get('cue'), w + '.react.cue') if r.get('cue') else (None, None)
    se, sz = bil(r['stops'], w + '.react.stops')
    ee, ez = bil(r.get('eyes'), w + '.react.eyes') if r.get('eyes') else (None, None)
    te, tz = bil(r.get('then'), w + '.react.then') if r.get('then') else (None, None)
    # 1.9.0: the cue prints exactly as written; the stop names its reactor (the first pronoun of the stop, never of the
    # cue) when the reactor is someone else, or when a cue opens the sentence (who stops is then no longer its subject)
    stop_en = se + ((', ' + ee) if ee else '')
    stop_zh = None if sz is None else sz + (('，' + ez) if ez else '')
    if who != b.get('who') or ce:
        stop_en = tag_first(stop_en, who)
        stop_zh = tag_first(stop_zh, who, zh=True) if stop_zh is not None else None
    if tone == 'live':
        # 2.1: the live scene: no held half-second; the whole body answers the cue at once, then the decision
        be, bz = bil(r.get('body'), w + '.react.body') if r.get('body') else (generic_body(stop_en, stop_zh) if generic
                                                                             else (None, None))
        en = '%s%s; %s%s%s' % ((ce + ': ') if ce else '', stop_en, LIVE_TAIL, (': ' + be) if be else '',
                               ('; then ' + te) if te else '')
        zh = None
        if stop_zh is not None:
            bzz = bz if bz is not None else be
            zh = '%s%s；全身跟着反应%s%s' % ((cz + '：') if cz else '', stop_zh, ('：' + bzz) if bzz else '',
                                     ('；然后' + tz) if tz else '')
    else:
        # 2.0: "a beat" is a method word: the stop holds for half a second (2.1: the quiet scene only)
        en = '%s%s; half a second of stillness%s; %s' % ((ce + ': ') if ce else '', stop_en,
                                                         ('; then ' + te) if te else '', STOP_TAIL)
        zh = None
        if stop_zh is not None:
            zh = '%s%s，停住半秒%s；这一停就是全部反应' % ((cz + '：') if cz else '', stop_zh, ('；然后' + tz) if tz else '')
    slot = react_slot(r, b)
    if slot == 'by':
        return {'by': timed_out(t, en, zh)}
    if slot == 'lands':
        return {'lands': timed_out(t, en, zh)}
    v = timed_out(t, en, zh)
    return {'leak': dict({'who': who}, **(v if isinstance(v, dict) else {'en': v}))}


def react_slot(r, b):
    """2.0: where a reaction prints: the beat's own person with no `by` -> `by`; the partner (`to`) with no `lands` ->
    `lands`; else `leak` with its owner (a beat holds one leak: a `react` and a `leak` there collide, A-REACT)."""
    who = (r.get('who') if isinstance(r, dict) else None) or b.get('who')
    if who == b.get('who') and 'by' not in b:
        return 'by'
    if who == b.get('to') and who != b.get('who') and 'lands' not in b:
        return 'lands'
    return 'leak'


def heading_angle(raw):
    """2.1: the face angle a Form B `shot` heading names ("over Luka's shoulder" -> ots, "deep three-quarter" ->
    deep_34, "three-quarter" -> three_quarter, "front on" / "frontal" -> frontal), else None."""
    try:
        en = (bil(raw.get('shot'), 'shot')[0] or '').lower() if raw.get('shot') is not None else ''
    except SpecError:
        en = ''
    if re.search(r"\bover\b[^,;]*\bshoulder", en):
        return 'ots'
    if re.search(r'\bdeep three[- ]quarter', en):
        return 'deep_34'
    if re.search(r'\bthree[- ]quarter', en):
        return 'three_quarter'
    if re.search(r'\bfront(?:al)?\b', en):
        return 'frontal'
    return None


def key_want(b, o):
    """2.1: the sizes the turn or the peak of a beat plays in: the peak close-up or extreme close-up; a turn made with
    the hands or the body medium or closer, a turn on the face chest-up or closer. `b` the compact beat, `o` its Form A."""
    if b.get('peak'):
        return PEAK_SIZES
    tr = o.get('turn') or {}
    act = E(tr.get('by')) or E(o.get('by')) or ''
    kind = act_kind(act)
    if kind == 'hand' and any(x in act for x in REACT_TAILS) and isinstance(b.get('react'), dict) and b['react'].get('eyes'):
        kind = 'face'
    return ('medium',) + FACE_SIZES if kind in ('hand', 'body') else FACE_SIZES


def frame_fill(b, o, w, notes):
    """2.1: the frame Form A carries for the turn and the peak. The peak with no size anywhere (no `force.size`, no size
    in `shot`) gets a close-up at a face angle; a turn or a peak whose size is right and has no angle gets the angle of
    its `shot` heading, else three-quarter (2.0 stopped these with FIX A-SIZE while the docs said NOTE). Never a medium.
    Returns the new force, or None to keep the beat's own."""
    if not (b.get('peak') or b.get('turn')) or b.get('type') in FIGHT_TYPES:
        return None                     # a fight beat's force is the fight skill's
    fo = dict(b.get('force') or {})
    want = key_want(b, o)
    size, back, src = beat_frame(b)
    if back:
        return None
    if size is None and b.get('peak'):
        fo['size'] = 'close'
        fo['angle'] = fo.get('angle') if fo.get('angle') in FACE_ANGLES else (heading_angle(b) or DEFAULT_ANGLE)
        notes.append(('A-SIZE', w, '2.1: the peak gets a close-up at a face angle (force %s); force "tight" for an extreme '
                      'close-up' % json.dumps(fo)))
        return fo
    if size in want and not fo.get('angle'):
        if src == 'shot':
            if size == 'medium':
                return None             # never a medium written by the builder (2.0's FIX stays)
            fo['size'] = size
        fo['angle'] = heading_angle(b) or DEFAULT_ANGLE
        notes.append(('A-SIZE', w, '2.1: the %s\'s %s got the face angle "%s" (force %s)'
                      % ('peak' if b.get('peak') else 'turn', SIZE_WORD.get(size, size), fo['angle'], json.dumps(fo))))
        return fo
    return None


def build_form_a(spec):
    """Form A from the compact spec. Returns (form_a, extras) where extras keeps what Form B needs."""
    if not isinstance(spec, dict) or not isinstance(spec.get('beats'), list) or not spec['beats']:
        raise SpecError('the spec needs a list of `beats`')
    unknown = [k for k in spec if k not in COMPACT_TOP and not k.startswith('_')]
    if unknown:
        raise SpecError('unknown top-level field(s): %s' % ', '.join(unknown))
    if spec.get('tone') is not None and spec['tone'] not in TONES:
        raise SpecError('tone: "live" (the default) or "quiet" (a still scene: the held stop), got %s'
                        % json.dumps(spec['tone'], ensure_ascii=False))
    people = spec.get('people') or {}
    want, hides, plays, tells, tasks, voices = {}, {}, {}, {}, {}, {}
    for who, rec in people.items():
        if not TAG.fullmatch(who):
            raise SpecError('people: "%s" is not an @tag' % who)
        if rec.get('want') is not None:
            want[who] = out(*bil(rec['want'], 'people.%s.want' % who))
        if rec.get('voice') is not None and any(bil(rec['voice'], 'people.%s.voice' % who)):
            # 21.11: the voice goes to the scene engine too, where it reads it: `people.<tag>.voice` (an empty voice
            # never reaches it: it would blank the bible's)
            voices[who] = out(*bil(rec['voice'], 'people.%s.voice' % who))
        if rec.get('hides') is not None:
            hides[who] = out(*bil(rec['hides'], 'people.%s.hides' % who))
        if rec.get('tell') is not None:
            tells[who] = timed(rec['tell'], 'people.%s.tell' % who)
        if rec.get('task') is not None:
            if not isinstance(rec['task'], dict) or not any(rec['task'].get(k) for k in TASK_KEYS):
                raise SpecError('people.%s.task: an object with %s' % (who, ', '.join(TASK_KEYS)))
            tasks[who] = {k: out(*bil(rec['task'][k], 'people.%s.task.%s' % (who, k))) for k in TASK_KEYS if rec['task'].get(k)}
    props, prop_names = {}, {}
    for key, p in (spec.get('props') or {}).items():
        p = dict(p)
        if 'name' in p:
            prop_names[key] = bil(p.pop('name'), 'props.%s.name' % key)
        rows = []
        for i, r in enumerate(p.get('states') or []):
            if not isinstance(r, list) or len(r) != 4:
                raise SpecError('props.%s.states[%d]: a row is [look, from s, to s, where]' % (key, i))
            rows.append([out(*bil(r[0], 'props.%s.states[%d]' % (key, i))), r[1], r[2], out(*bil(r[3], 'props.%s.states[%d]' % (key, i)))])
        if 'states' in p:
            p['states'] = rows
        props[key] = p
    beats, pairs_shown, pair_notes, t0 = [], [], [], 0.0
    react_leaks, slot_fixes = set(), []
    spans, frame_notes = [], []
    generic_used = False                # 2.1: the generic body list prints once per scene
    for i, b in enumerate(spec['beats']):
        w = 'beats[%d]' % i
        bad = [k for k in b if k not in COMPACT_BEAT and not k.startswith('_')]
        if bad:
            raise SpecError('%s: unknown field(s) %s' % (w, ', '.join(bad)))
        t1 = t0 + float(b.get('t', 0))
        spans.append((t0, t1))
        o = {}
        for k in ('type', 'who', 'to', 'with', 't', 'peak', 'key', 'thing'):
            if k in b:
                o[k] = b[k]
        for k in ('do', 'against', 'face', 'sfx', 'end', 'wants'):
            if k in b:
                o[k] = out(*bil(b[k], '%s.%s' % (w, k)))
        shown = None
        if 'by' in b:
            o['by'] = timed_out(*timed(b['by'], w + '.by'))
        if 'react' in b:
            tone_b = beat_tone(spec, b)
            o.update(react_out(b['react'], b, w, tone_b, generic=not generic_used))
            if tone_b == 'live' and not (isinstance(b['react'], dict) and b['react'].get('body')):
                generic_used = True
            if react_slot(b['react'], b) == 'leak':
                react_leaks.add(i)
                if 'leak' in b:
                    slot_fixes.append(('A-REACT', w, 'this beat holds a `leak` and a `react` that both print as its leak: '
                                       'give the reaction or the tell a beat of its own'))
        why_en, why_zh = bil(b.get('why'), w + '.why')
        if 'pair' in b:
            # 2.0: a pair is a feeling label ("courtesy over anger"): a note for the writer, never printed
            bil(b['pair'], w + '.pair')
            pair_notes.append(('A-PAIR', w + '.pair', 'a pair is a note for you and is never printed (2.0): the task, '
                               'the acts and their causes carry it'))
        if why_en is not None:
            o['why'] = out(why_en, why_zh)
        turn_pair = None
        if 'turn' in b:
            tr = b['turn']
            if isinstance(tr, list) and len(tr) == 3:
                tr = {'t': tr[0], 'cause': tr[1], 'by': tr[2]}
            if not isinstance(tr, dict):
                raise SpecError('%s.turn: a turn is {"t", "cause", "by"} (or [t, cause, by])' % w)
            ce, cz = bil(tr.get('cause'), w + '.turn.cause')
            if 'pair' in tr:
                bil(tr['pair'], w + '.turn.pair')
                pair_notes.append(('A-PAIR', w + '.turn.pair', 'a pair is a note for you and is never printed (2.0)'))
            o['turn'] = {'t': tr.get('t'), 'cause': out(ce, cz), 'by': out(*bil(tr.get('by'), w + '.turn.by'))}
        if 'say' in b:
            says = []
            raw = b['say']
            if isinstance(raw, dict):
                raw = [raw]                     # one line as one object, the video spec's own form (1.7.1)
            if not isinstance(raw, list):
                raise SpecError('%s.say: a list of {who, line, t, act, colour, shape, cause, zh}, or one such object' % w)
            for j, s in enumerate(raw):
                ws = '%s.say[%d]' % (w, j)
                if not isinstance(s, dict):
                    raise SpecError('%s: a say item is {who, line, t, act, colour, shape, cause, zh}, got %s'
                                    % (ws, json.dumps(s, ensure_ascii=False)[:60]))
                for k in ('act', 'colour', 'cause'):
                    if s.get(k) is not None and not isinstance(s[k], str):
                        raise SpecError('%s.%s: one English string' % (ws, k))
                item = {'who': s.get('who'), 'line': s.get('line')}
                if 'how' in s:
                    item['how'] = out(*bil(s['how'], ws + '.how'))
                elif 'colour' in s:
                    cause = (s.get('cause') or '').strip()
                    joiner = ' ' if cause.split(' ', 1)[0].lower() in JOIN_WORDS else ', '
                    shape = bil(s.get('shape'), ws + '.shape')[0] if s.get('shape') is not None else ''
                    shape = (shape or '').strip()
                    en = '%s %s%s%s' % ((s.get('act') or '').strip(), (s.get('colour') or '').strip(), (joiner + cause) if cause else '',
                                        (', ' + shape) if shape else '')
                    item['how'] = out(en, s.get('zh'))
                for k in ('t', 'over', 'vo', 'to'):
                    if k in s:
                        item[k] = s[k]
                if spec.get('quick') is True:
                    # Keep the heard reaction on its utterance even when the listener speaks next.
                    for k in ('until', 'listen', 'group', 'lang'):
                        if k in s:
                            item[k] = s[k]
                says.append(item)
            o['say'] = says
        if 'leak' in b:
            lk = b['leak']
            lwho = lk.get('who') if isinstance(lk, dict) else None
            lt, len_, lzh = timed({k: x for k, x in lk.items() if k != 'who'} if isinstance(lk, dict) else lk, w + '.leak')
            if lwho and lwho != b.get('who'):
                len_, lzh = tag_first(len_, lwho), (tag_first(lzh, lwho, zh=True) if lzh is not None else None)
            v = timed_out(lt, len_, lzh)
            o['leak'] = dict({'who': lwho}, **(v if isinstance(v, dict) else {'en': v})) if lwho else v
        if 'lands' in b:
            o['lands'] = timed_out(*timed(b['lands'], w + '.lands'))
        if 'listens' in b:
            ls = b['listens']
            lo = {'who': ls.get('who')}
            if 'wants' in ls:
                lo['wants'] = out(*bil(ls['wants'], w + '.listens.wants'))
            if 'by' in ls:
                lo['by'] = timed_out(*timed(ls['by'], w + '.listens.by'))
            o['listens'] = lo
        if 'force' in b:
            o['force'] = b['force']
        filled = frame_fill(b, o, w, frame_notes)
        if filled is not None:
            o['force'] = filled
        beats.append(o)
        pairs_shown.append((shown, turn_pair))
        t0 = t1
    # each tell goes to the beat that holds its second; the beat's own person first
    fixes, notes, placed = [], [], {}
    holder = {}
    for who, (t, en, zh) in tells.items():
        sec = float(t) if t is not None else float(LEAD_T.match(en).group(1))
        k = next((n for n, (a, z) in enumerate(spans) if a < sec <= z), None)
        if k is None:
            raise SpecError('people.%s.tell: %s s lies outside the scene (0-%s s)' % (who, fmt(sec), fmt(t0)))
        holder[who] = (k, sec)
    for who in sorted(tells, key=lambda x: (beats[holder[x][0]].get('who') != x, list(tells).index(x))):
        t, en, zh = tells[who]
        k, sec = holder[who]
        if 'leak' in beats[k]:
            # two tells in one beat: the second moves to a second of its own in the nearest beat with room
            other = beats[k]['leak'].get('who') if isinstance(beats[k]['leak'], dict) else None
            other = other or beats[k].get('who')
            other = ("%s's reaction" if k in react_leaks else "%s's tell") % other
            free = sorted((n for n in range(len(beats)) if 'leak' not in beats[n] and spans[n][1] - spans[n][0] >= 2.5),
                          key=lambda n: (min(abs(sec - spans[n][0]), abs(sec - spans[n][1])), beats[n].get('who') != who))
            if not free:
                fixes.append(('A-TELL', 'people.%s.tell' % who, 'beats[%d] (%s-%s s) already holds %s; no beat of 2.5 s '
                              'or more is free: give one of the two `hides` to a beat of its own, or drop one tell'
                              % (k, fmt(spans[k][0]), fmt(spans[k][1]), other)))
                continue
            n = free[0]
            a, z = spans[n]
            new = min(max(round((a + z) / 2 * 2) / 2, a + 1.0), z - 1.0)
            notes.append(('A-TELL', 'people.%s.tell' % who, 'beats[%d] (%s-%s s) already holds %s; this tell moves '
                          'from %s s to %s s in beats[%d] (%s-%s s): give it another second there in `tell` if you like'
                          % (k, fmt(spans[k][0]), fmt(spans[k][1]), other, fmt(sec), fmt(new), n, fmt(a), fmt(z))))
            en = LEAD_T.sub('', en) if t is None else en
            zh = re.sub(r'^\d+(?:\.\d+)?秒时\s*', '', zh) if (t is None and zh) else zh
            k, t, sec = n, new, new
        if beats[k].get('who') != who:
            en, zh = tag_first(en, who), (tag_first(zh, who, zh=True) if zh is not None else None)
        v = timed_out(t, en, zh)
        if beats[k].get('who') != who:
            v = dict({'who': who}, **(v if isinstance(v, dict) else {'en': v}))
        beats[k]['leak'] = v
        placed[who] = sec
    ordered = []
    for o in beats:
        ordered.append({k: o[k] for k in BEAT_KEYS if k in o})
    fa = {}
    if spec.get('direction') is not None:
        fa['direction'] = out(*bil(spec['direction'], 'direction'))
    if want:
        fa['want'] = want
    # 2.0: no `plays`: a pair label never reaches the prompt; the task carries the person
    if tasks:
        fa['tasks'] = {who: dict(({'wants': want[who]} if who in want else {}), **({'hides': hides[who]} if who in hides else {}),
                                 **v) for who, v in tasks.items()}
    if hides:
        fa['hides'] = hides
    if voices:
        # 21.11: the scene engine reads the voice at `people.<tag>.voice`; this record merges into the scene spec's
        # `people` (or the bible's record) field by field, never in place of it
        fa['people'] = {who: {'voice': v} for who, v in voices.items()}
    if props:
        fa['props'] = props
    fa['beats'] = ordered
    return fa, {'prop_names': prop_names, 'pairs': pairs_shown, 'spans': spans, 'dur': t0, 'fixes': fixes + slot_fixes,
                'notes': notes + pair_notes + frame_notes, 'react_leaks': react_leaks}


# ------------------------------------------------------------------ the rules

NOTES = []   # advice printed with a clean build (never blocks): the director's own words stay as written


def lint(spec, fa):
    """the FIXES: (code, where, message); advice goes to NOTES."""
    fixes = []
    del NOTES[:]

    def fix(code, where, msg):
        fixes.append((code, where, msg))

    def note(code, where, msg):
        NOTES.append((code, where, msg))

    lines = [s.get('line').lower() for b in fa['beats'] for s in (b.get('say') or []) if isinstance(s.get('line'), str)]

    def words_rules(where, v, smile_ok=False, tear_ok=False, sob_ok=False, label_ok=False, open_peak=False):
        """smile_ok: the laugh beat (2.0: laugh words only; smile words never). open_peak (2.1): the peak beat plays
        open: tears, wet eyes, a sob, bursting into tears pass there; every other beat keeps the 2.0 rules, and a tear
        plays only in the peak beat (2.0: in the `by` of any beat)."""
        if open_peak:
            tear_ok = sob_ok = True
        en, zh = E(v) or '', Z(v)
        t = re.sub(r'\{[^{}]*\}', '{}', en)
        tq = unquote_lines(t, lines)          # the line's own words in quotes ("leaning hard on 'No'") pass NEG and FIRST
        crew = crew_word(t)
        for found, code, name in ((NEG.search(tq), 'A-WORD', 'a negation'), (SIMILE.search(t), 'A-WORD', 'a simile'),
                                  (FIRST.search(tq), 'A-WORD', 'a first-person word'),
                                  (crew, 'A-WORD', 'a camera or crew noun'),
                                  (eye_light_word(t), 'A-FACE', 'a light or glow word at the eyes'),
                                  (None if open_peak else WET_NEAR_EYE.search(t), 'A-FACE', 'a wet word at the eyes')):
            if found:
                fix(code, where, '%s ("%s"): write what is there, as an act' % (name, found if isinstance(found, str) else found.group(0)))
        edge = None if (where == 'sound' or where.endswith('sfx')) else \
            (FRAME_EDGE.search(tq) or (ZH_FRAME_EDGE.search(zh) if zh else None))     # an off-screen sound is a sound
        if edge:                              # 21.11: advice, the scene engine's rule (never blocks)
            note('A-EDGE', where, 'a frame word ("%s"): the scene engine writes the frame and the sides; name the person or '
                 'the thing the eyes go to and where it is in the place ("her eyes go to @teo at the back door")'
                 % edge.group(0))
        if SMILE_WORD.search(tq):
            fix('A-SMILE', where, '"%s" prints as a grin (2.0: no smile words in any field): write the face event in a '
                'close-up ("the outer corners of her eyes crease"), or a laugh '
                'as the ladder when the scene has one' % SMILE_WORD.search(tq).group(0))
        elif not smile_ok and LAUGH.search(tq):
            fix('A-SMILE', where, 'a laugh word ("%s") outside the laugh beat: the laugh is a ladder in the beat whose act '
                'it is, in a close-up; a laugh before a line turns into a grin' % LAUGH.search(tq).group(0))
        if not tear_ok and tear_word(t):
            fix('A-FACE', where, '"%s" outside the peak beat (2.1: tears play in the open peak only)' % tear_word(t))
        if not sob_ok and SOB.search(t):
            fix('A-FACE', where, '"%s" in an acting field: a sob goes in `sfx` only' % SOB.search(t).group(0))
        if '…' in en or '...' in en:
            fix('A-WORD', where, 'an ellipsis')
        fp = r'(?:mouth|lips?|corners?|jaw|brows?|eyebrows?|lids?|eyelids?|eyes?|chin|face|nostrils?|cheeks?|head|nod)'
        mm = re.search(r'(?:\b\d+(?:\.\d+)?\s?mm\b|\bmillimet\w*)[^.;]{0,40}?\b' + fp + r'\b|\b' + fp +
                       r'\b[^.;]{0,40}?(?:\b\d+(?:\.\d+)?\s?mm\b|\bmillimet\w*)', tq, re.I)   # 2.0: on the face only
        if mm:
            fix('A-FACE', where, 'a size in millimetres on the face ("%s") renders as a grimace or nothing: centimetres and '
                'half-seconds, the mouth only in a close-up' % mm.group(0)[:40])
        tql = OPEN_PEAK_OK.sub(' ', tq) if open_peak else tq    # 2.1: "bursts into tears" is the open peak's
        lit = LITERAL.search(tql) or (None if label_ok else LABEL.search(tql))
        if lit:
            fix('A-LIT', where, 'a literal face or a feeling label ("%s") plays as theatre: write the STOP: what the person was '
                'doing, where the hands stop, the one thing that moves (the eyes go to the sound), half a second, then the next decision '
                '(`react`), or give the person a `task` that carries it' % lit.group(0))
        meth = METHOD.search(tq)
        if meth:
            fix('A-METHOD', where, 'a word of the method ("%s") prints into the prompt: keep want, tactic, task and beat in the '
                'spec; write "needs", "so that", "half a second later"' % meth.group(0))
        uni = UNISON.search(tq)
        if uni:
            fix('A-UNISON', where, 'people react together ("%s"): stagger them: the nearest stops first, the next about a second later, '
                'one keeps working' % uni.group(0))
        if zh is not None:
            zq = unquote_lines(zh, lines, zh=True)
            zcrew = ZH_CREW.search(zh)
            if zcrew and zcrew.group(0) == '相机' and re.search(r'\bcamera\b', t, re.I) and not crew:
                zcrew = None                  # the camera the story holds, as in en
            for found, code, name in ((zh_neg_word(zq), 'A-WORD', 'a negation'), (ZH_SIMILE.search(zh), 'A-WORD', 'a simile'),
                                      (ZH_FIRST.search(zq), 'A-WORD', 'a first-person word'),
                                      (zcrew, 'A-WORD', 'a camera or crew noun'),
                                      (None if open_peak else ZH_WET.search(zh), 'A-FACE', 'a wet or light word at the eyes')):
                if found:
                    fix(code, where, 'zh: %s ("%s")' % (name, found if isinstance(found, str) else found.group(0)))
            zql = ZH_OPEN_PEAK_OK.sub('·', zq) if open_peak else zq
            zlit = ZH_LITERAL.search(zql) or (None if label_ok else ZH_LABEL.search(zql))
            if zlit:
                fix('A-LIT', where, 'zh: a literal face or a feeling label ("%s"): write the stop (react)' % zlit.group(0))
            if ZH_METHOD.search(zq):
                fix('A-METHOD', where, 'zh: a word of the method ("%s")' % ZH_METHOD.search(zq).group(0))
            if ZH_UNISON.search(zq):
                fix('A-UNISON', where, 'zh: people react together ("%s"): stagger them' % ZH_UNISON.search(zq).group(0))
            if ZH_SMILE_WORD.search(zq):
                fix('A-SMILE', where, 'zh: a smile word ("%s") prints as a grin' % ZH_SMILE_WORD.search(zq).group(0))
            elif not smile_ok and ZH_LAUGH.search(zq):
                fix('A-SMILE', where, 'zh: a laugh word ("%s") outside the laugh beat' % ZH_LAUGH.search(zq).group(0))
            if not CJK.search(zh):
                fix('A-LANG', where, 'the zh side is not Chinese')
            if CJK.search(en):
                fix('A-LANG', where, 'Chinese in the en side')
            if sorted(SEC_EN.findall(en), key=float) != sorted(SEC_ZH.findall(zh), key=float):
                fix('A-LANG', where, 'the seconds differ: en %s, zh %s' % (SEC_EN.findall(en), SEC_ZH.findall(zh)))
            if sorted(set(TAG.findall(en))) != sorted(set(TAG.findall(zh))):
                fix('A-LANG', where, 'the @tags differ: en %s, zh %s' % (sorted(set(TAG.findall(en))), sorted(set(TAG.findall(zh)))))
            if re.search(r'@\w+(?=[^\w\s])', zh):
                fix('A-LANG', where, 'an @tag in zh needs a space after it')

    for who, rec in (spec.get('people') or {}).items():
        if rec.get('voice') is not None:
            en, zh = bil(rec['voice'], 'people.%s.voice' % who)
            m = DAMP.search(en or '') or (ZH_DAMP.search(zh) if zh else None)
            if m:
                fix('A-DAMP', 'people.%s.voice' % who, 'a damping word ("%s"): a voice line is the language, the accent with its markers, the age' % m.group(0))
    for who, rec in (spec.get('people') or {}).items():
        if rec.get('voice') is not None:                # 2.0: a voice line prints (Form B): no feeling label in it
            ve, vz = bil(rec['voice'], 'people.%s.voice' % who)
            lab = LABEL.search(ve or '') or (ZH_LABEL.search(vz) if vz else None)
            if lab:
                fix('A-LIT', 'people.%s.voice' % who, 'a feeling label in the voice ("%s"): the language, the accent, the age'
                    % lab.group(0))
    for k in ('want', 'hides'):
        for who, v in (fa.get(k) or {}).items():
            words_rules('%s.%s' % (k, who), v)
    for who, tk in (fa.get('tasks') or {}).items():
        for k in TASK_KEYS:
            if tk.get(k) is not None:
                words_rules('tasks.%s.%s' % (who, k), tk[k])
    if fa.get('direction') is not None:
        words_rules('direction', fa['direction'])
    if spec.get('note') is not None:                    # 2.0: printed in ACTING, so checked like any acting text
        words_rules('note', out(*bil(spec['note'], 'note')))
    if spec.get('sound') is not None:
        words_rules('sound', out(*bil(spec['sound'], 'sound')), smile_ok=True, tear_ok=True, sob_ok=True, label_ok=True)
    for th, p in (fa.get('props') or {}).items():
        for i, r in enumerate(p.get('states') or []):
            if re.search(r"\bon @\w+\b(?!['’])|\bon @\w+['’]s\s+(?:hands?|head|feet|foot|shoulders?|wrists?|fingers?|neck|"
                         r"face|arms?|body|back|chest|lap|knees?|hips?|waist|ears?|nose|eyes)\b", E(r[3]) or ''):  # 2.0: "on @ivo's side" is a place
                fix('A-PROP', 'props.%s.states[%d]' % (th, i), 'a worn row names the wearer ("%s"): write "worn on her ..."' % E(r[3]))
            for cell in (r[0], r[3]):                  # 2.0: a prop row prints (PROPS): no feeling label in it
                lab = LABEL.search(E(cell) or '')
                if lab:
                    fix('A-LIT', 'props.%s.states[%d]' % (th, i), 'a feeling label in a prop row ("%s")' % lab.group(0))
    beats = fa['beats']
    peaks = [i for i, b in enumerate(beats) if b.get('peak')]
    if len(peaks) != 1:
        fix('A-PEAK', 'beats', '%d beats carry `peak` (one per scene)' % len(peaks))
    hides_who = set((fa.get('hides') or {}).keys())
    leakers = set()
    t0 = 0.0
    n = len(beats)
    for i, b in enumerate(beats):
        w = 'beats[%d]' % i
        t1 = t0 + float(b.get('t', 0))
        lk = b.get('leak')
        if lk:
            rraw = spec['beats'][i].get('react') if i < len(spec['beats']) else None
            if not (isinstance(rraw, dict) and react_slot(rraw, spec['beats'][i]) == 'leak'):     # 2.0: a reaction is no tell
                leakers.add((lk.get('who') if isinstance(lk, dict) else None) or b.get('who'))
        turn = b.get('turn') or {}
        lis = b.get('listens') or {}
        acts = [b.get('by'), lk, turn.get('by')]
        smile_beat = any(LAUGH.search(E(x) or '') for x in acts if x) or any(ZH_LAUGH.search(Z(x) or '') for x in acts if x)
        if smile_beat:
            timed_acts = [x for x in (b.get('by'), lk, turn.get('by'), b.get('lands'), lis.get('by')) if x]
            st_smile = [lead_t(x) for x in timed_acts if (LAUGH.search(E(x) or '') or ZH_LAUGH.search(Z(x) or ''))]
            st_cover = [lead_t(x) for x in timed_acts if (COVER.search(E(x) or '') or ZH_COVER.search(Z(x) or ''))]
            if COVER.search(E(b.get('do')) or '') or ZH_COVER.search(Z(b.get('do')) or ''):
                st_cover.append(t0)
            st_smile = [x for x in st_smile if x is not None]
            st_cover = [x for x in st_cover if x is not None]
            if st_smile and st_cover and min(st_cover) < min(st_smile) + 1.0:
                fix('A-HIDE', w, 'the laugh or smile at %s s plays behind a hand or prop over the mouth (at %s s): let the face '
                    'read first in the close-up (the eyes give way, a mouth corner lifts and is pressed back, a short laugh of '
                    'breath through the nose), the hand or the prop 1 s later or not at all' % (fmt(min(st_smile)), fmt(min(st_cover))))
        op = bool(b.get('peak'))              # 2.1: the open peak (tears, wet eyes, a sob) in the peak beat only
        tear_by = op and tear_word(E(b.get('by')) or '') is not None
        if not b.get('do'):
            fix('A-TIME', w, 'every beat has a `do`')
        for k in ('do', 'by', 'why', 'against', 'face', 'end', 'wants'):
            if k in b:
                words_rules('%s.%s' % (w, k), b[k], smile_ok=smile_beat, tear_ok=(k == 'by' and tear_by), open_peak=op)
        if 'sfx' in b:
            words_rules(w + '.sfx', b['sfx'], smile_ok=True, tear_ok=True, sob_ok=True, label_ok=True)
        for k, v in (('leak', lk), ('lands', b.get('lands')), ('turn.cause', turn.get('cause')), ('turn.by', turn.get('by')),
                     ('listens.wants', lis.get('wants')), ('listens.by', lis.get('by'))):
            if v:
                words_rules('%s.%s' % (w, k), {k2: x for k2, x in v.items() if k2 != 'who'} if isinstance(v, dict) else v, smile_ok=smile_beat,
                            open_peak=op)
        for k, v in (('by', b.get('by')), ('leak', lk), ('lands', b.get('lands')), ('listens.by', lis.get('by'))):
            if not v:
                continue
            s = lead_t(v)
            if s is None:
                fix('A-TIME', '%s.%s' % (w, k), 'opens with its second ("at 21s ...")')
            elif not (t0 + 0.99 <= s <= t1):
                fix('A-TIME', '%s.%s' % (w, k), 'at %s s sits outside %s-%s s or within 1 s of the cut' % (fmt(s), fmt(t0), fmt(t1)))
        if turn:
            if not all(turn.get(k) for k in ('t', 'cause', 'by')):
                fix('A-TIME', w + '.turn', 'a turn needs t, cause and by (missing: %s): give its second as `t`'
                    % ', '.join(k for k in ('t', 'cause', 'by') if not turn.get(k)))
            elif not (t0 + 0.99 <= float(turn['t']) <= t1):
                fix('A-TIME', w + '.turn', 'at %s s sits outside %s-%s s' % (fmt(turn['t']), fmt(t0), fmt(t1)))
        fo = b.get('force') or {}
        key_beat = bool(b.get('peak') or turn)
        if key_beat:
            # 2.1: the peak plays close-up or extreme close-up; a turn with the hands or the body medium or closer, a turn
            # on the face chest-up or closer (2.0 held a hand act at medium only: the peaks came out small)
            craw = spec['beats'][i] if i < len(spec['beats']) else {}
            want = key_want(craw, b)
            if fo.get('size') not in want or fo.get('angle') not in FACE_ANGLES:
                msg = 'the %s plays %s with a face angle (three_quarter, ots, deep_34, frontal); force is %s' \
                    % ('peak' if b.get('peak') else 'turn', ' or '.join(SIZE_WORD.get(x, x) for x in want), json.dumps(fo))
                if fo.get('size') in want:
                    fix('A-SIZE', w, msg + '; the size is right: the angle "%s" sees no face: force a face angle'
                        % fo.get('angle'))
                elif director_size(fo, want):
                    note('A-SIZE', w, msg + ': kept as forced (a size with no face angle is the director\'s frame); '
                         'the face or the hands may not read')
                elif b.get('peak'):
                    fix('A-SIZE', w, msg + '; 2.1: the peak plays close: force {"size": "close", "angle": "%s"} (or '
                        '"tight" for an extreme close-up); a peak made with the hands brings the hand up into the face\'s '
                        'frame, or plays its hand act in the beat before; a size the director asked for: force that size '
                        'alone, with no face angle' % (fo.get('angle') if fo.get('angle') in FACE_ANGLES else DEFAULT_ANGLE))
                else:
                    fix('A-SIZE', w, msg + '; a size the director asked for: force that size alone, with no face angle')
            if fo.get('size') == 'insert':
                fix('A-SIZE', w, 'the turn or peak sits in an insert')
        says = b.get('say') or []
        if says and float(b.get('t', 0)) < (5 if i == n - 1 else 4):
            fix('A-ROOM', w, 'a beat with a line runs %s s (4 s or more, 5 s as the last beat)' % fmt(b.get('t', 0)))
        for j, s in enumerate(says):
            ws = '%s.say[%d]' % (w, j)
            line = s.get('line') or ''
            raw = spec['beats'][i].get('say') if i < len(spec['beats']) else None
            raw = [raw] if isinstance(raw, dict) else (raw or [])
            src = raw[j] if j < len(raw) else {}
            if not isinstance(line, str) or not line.strip():
                other = [k for k in ('text', 'words', 'dialogue', 'lines') if isinstance(src, dict) and k in src]
                fix('A-LINE', ws, 'a line is one string, as written, in `line`%s'
                    % (' (rename `%s` to `line`)' % other[0] if other else ''))
                continue
            c = words(line)
            if c > 8:
                note('A-LINE', ws, '"%s" has %d words: a written line plays best at 2-8 words; keep it if it is the script' % (line, c))
            if '…' in line or '...' in line:
                note('A-LINE', ws, '"%s" has an ellipsis (it tends to be mumbled); keep it if it is the script' % line)
            if len(re.findall(r'[.!?](?=\s|$)', line.strip())) > 2:
                note('A-LINE', ws, '"%s" has more than two sentences; keep it if it is the script' % line)
            how = s.get('how')
            if not how:
                fix('A-COLOUR', ws, 'no delivery: a speech act + ONE live colour (%s) + the cause' % ', '.join(COLOURS))
            else:
                he, hz = E(how), Z(how)
                given = (src.get('colour') or '').strip().lower() if isinstance(src, dict) else ''
                if given and given not in COLOURS:
                    fix('A-COLOUR', ws, '"%s" is no live colour; use one of %s' % (given, ', '.join(COLOURS)))
                found = re.findall(r'\b(?:%s)\b' % '|'.join(COLOURS), he, re.I)
                if len(found) != 1:
                    fix('A-COLOUR', ws, '"%s" carries %d live colours (one of %s)' % (he, len(found), ', '.join(COLOURS)))
                for bad, why in ((FLAT_COLOURS, 'sounds flat'), (SMILE_COLOURS, 'draws a smile')):
                    m = re.search(r'\b(?:%s)\b' % '|'.join(bad), he, re.I)
                    if m:
                        fix('A-COLOUR', ws, '"%s" %s; use one of %s' % (m.group(0), why, ', '.join(COLOURS)))
                m = delivery_damp(src, he)
                if m:
                    fix('A-DAMP', ws, 'a damping word in the delivery ("%s") flattens the voice' % m)
                if words(he) > 14:
                    fix('A-COLOUR', ws, 'the delivery "%s" runs over 14 words' % he)
                if not SHAPE_EN.search(he):
                    fix('A-SHAPE', ws, 'the delivery "%s" has no vocal shape: say where the pitch, stress or breath moves '
                        '("the last word dropping", "rising on the last word", "the voice cracking on \'spring\'", '
                        '"leaning hard on the first word", "the breath catching before it", "a fraction too fast")' % he)
                if hz is not None:
                    zc = ZH_COLOUR_ANY.findall(hz)
                    if len(zc) != 1:
                        fix('A-COLOUR', ws, 'zh delivery "%s" carries %d colours (one of %s)' % (hz, len(zc), ', '.join(COLOURS.values())))
                    elif zc[0] in ZH_FLAT:
                        fix('A-COLOUR', ws, 'zh "%s" sounds flat' % zc[0])
                    elif len(found) == 1 and COLOURS[found[0].lower()] != zc[0]:
                        fix('A-COLOUR', ws, 'zh colour %s differs from en %s (%s)' % (zc[0], found[0], COLOURS[found[0].lower()]))
                    if ZH_SMILE_COLOUR.search(hz):
                        fix('A-COLOUR', ws, 'zh delivery draws a smile ("%s")' % ZH_SMILE_COLOUR.search(hz).group(0))
                    m = ZH_DAMP.search(hz)
                    if m:
                        fix('A-DAMP', ws, 'zh: a damping word in the delivery ("%s")' % m.group(0))
                    if not ZH_SHAPE.search(hz):
                        fix('A-SHAPE', ws, 'zh delivery "%s" has no vocal shape (最后一个词往下落, 最后一个词往上扬, '
                            '在某个词上嗓音一裂, 重音压在第一个词上, 话出口前呼吸一卡, 快了半拍)' % hz)
                words_rules(ws + '.how', how, open_peak=bool(b.get('peak')))
            st = s.get('t')
            if st is not None and spec.get('quick') is not True:
                win = line_window(line)
                tail = 2.0 if i == n - 1 else 0.7
                if float(st) < t0 + 0.99:
                    fix('A-ROOM', ws, '"%s" starts %.1f s after its cut (1 s or more)' % (line, float(st) - t0))
                if float(st) + win + tail > t1 + 0.05:
                    fix('A-ROOM', ws, '"%s" needs %.1f s and %.1f s clear after it; the beat ends at %s s' % (line, win, tail, fmt(t1)))
            # a key line plays chest-up or close (a hand act keeps the medium)
            if isinstance(src, dict) and src.get('key'):
                act = E(turn.get('by')) or E(b.get('by')) or ''
                want = ('medium',) + FACE_SIZES if hand_act(act) else FACE_SIZES
                if fo.get('size') not in want:
                    (note if director_size(fo, want) else fix)('A-SIZE', ws, 'a key line plays chest-up or close (force size is %s)'
                                                               % fo.get('size'))
            # a listener reaction
            spk = s.get('who') or b.get('who')
            hearer = s.get('to') or (b.get('to') if spk == b.get('who') else b.get('who'))
            nxt = beats[i + 1] if i + 1 < n else None
            lk_who = ((lk.get('who') if isinstance(lk, dict) else None) or b.get('who')) if lk else None
            reacted = (spec.get('quick') is True and bool(s.get('listen'))) or bool(s.get('over')) or (lis.get('who') and lis.get('who') != spk) or \
                (bool(b.get('lands')) and spk == b.get('who')) or (nxt is not None and nxt.get('who') == hearer and hearer != spk) or \
                (hearer and hearer != spk and lk_who == hearer and (st is None or (lead_t(lk) or t1) >= float(st))) or \
                (hearer and hearer != spk and b.get('who') == hearer and b.get('by') and   # 2.0: the hearer's own act
                 (st is None or (lead_t(b['by']) or 0) >= float(st)))
            if not reacted and not cannot_react(spec, fa, hearer, spk, how):
                fix('A-LISTEN', ws, '"%s" gets no listener reaction: `listens` here, a next beat with `who` %s, or `over`'
                    % (line, hearer or 'the listener'))
        t0 = t1
    for who in hides_who:
        if who not in leakers and not ((spec.get('people') or {}).get(who) or {}).get('tell'):
            fix('A-TELL', 'people.%s' % who, 'hides something with no tell: give `tell` [t, en, zh]' )
    lint_v2(spec, fa, fix, note)
    return fixes


# ------------------------------------------------------------------ 2.0 checks

def act_key(text):
    """2.0: the act a text names, for spotting a `do` clause that repeats `by` ("at 6s, he puts ..." = "he puts ..."):
    no second, no leading comma or subject, no cause in parentheses."""
    t = re.sub(r'^\d+(?:\.\d+)?秒时\s*', '', strip_t((text or '').strip()))
    t = re.sub(r'^[,;:，；\s]+', '', t)
    t = re.sub(r"^(?:he|she|they|@\w+)\s+|^(?:他们|她们|他|她)", '', t, flags=re.I)
    return re.split(r'[（(]', t)[0].strip()[:40].lower()


def face_event(text):
    """2.0: what the main act of a timed text moves: 'mouth' (the mouth, lips, jaw, chin: a close-up only), 'up' (an
    upward look: a close-up only), 'eyes' (the eyes, brows, lids, a blink, a swallow: chest-up or closer) or None (a hand,
    a prop, the body)."""
    t = strip_t(text or '').strip()
    t = re.sub(r'^\d+(?:\.\d+)?秒时\s*', '', t)
    t = re.sub(r'^(?:only|just|then|and)\s+', '', t, flags=re.I)
    if any(x in t for x in REACT_TAILS):
        return None                                    # a reaction stop is read from the spec's react (eyes channel)
    first = re.split(r'[;(]', t)[0]
    if not CJK.search(first) and LAUGH.search(first):
        return 'mouth'                                  # 2.0: a laugh step plays in a close-up
    if not CJK.search(first):
        kind = act_kind(first)
        if kind in ('hand', 'body') and not FACE_SUBJ.match(first):
            return None
        part = re.search(r'\b' + FACE_PART + r'\b', first, re.I)
        if not (FACE_SUBJ.match(first) or (kind == 'face' and part) or FACE_VERB.search(first)):
            return None                                 # a head turn or nod plays in a medium
        if MOUTH_RE.search(first.split(',')[0]):
            return 'mouth'
        return 'up' if UPWARD.search(first) else 'eyes'
    return None


def beat_frame(raw, fb_beat=None):
    """2.0: (size, back, source) of a beat: `force.size`, else the size its Form B `shot` heading opens with ("medium,
    over Nadia's shoulder ..."); a back is read from `force.angle` and from the heading."""
    fo = raw.get('force') or {}
    back = fo.get('angle') in ('back', 'behind')
    en = ''
    if raw.get('shot') is not None:
        try:
            en = (bil(raw['shot'], 'shot')[0] or '').lower()
        except SpecError:
            en = ''
        back = back or bool(re.search(r'\bfrom behind\b|\bfrom the back\b|\bback to the (?:lens|frame)\b|\bon (?:his|her|their) back\b', en))
    if fo.get('size'):
        return fo['size'], back, 'force'
    if en:
        segs = [x.strip() for x in re.split(r'[,;:(]', en) if x.strip()]
        head = next((x for x in segs if re.match(r'(?:extreme |medium[- ])?(?:close|chest|tight|insert|wide|full|medium|'
                                                  r'long|waist|cowboy|mcu|ecu)', x)), segs[0] if segs else '')
        for text in (head, en):
            whole = text is en
            if re.search(r'\bmedium[- ]close|\bchest[- ]up\b|\bmcu\b|head[- ]and[- ]shoulders' + ('' if whole else r'|\bchest\b'), text):
                return 'chest', back, 'shot'
            if re.search(r'\bextreme close|\bclose[- ]?up\b|\becu\b' + ('' if whole else r'|\bclose\b|\btight\b'), text):
                return 'close', back, 'shot'
            if re.search(r'\binsert\b', text) and not whole:
                return 'insert', back, 'shot'
            if re.search(r'\bmedium[- ]wide\b|\bwide shot\b|\bfull shot\b|\blong shot\b|\bestablishing\b' +
                         ('' if whole else r'|\bwide\b|\bfull\b'), text):
                return 'wide', back, 'shot'
            if re.search(r'\bmedium shot\b|\bwaist\b|\bcowboy\b' + ('' if whole else r'|\bmedium\b'), text):
                return 'medium', back, 'shot'
    return None, back, None


def lint_v2(spec, fa, fix, note):
    """2.0 (render tests and the merge of the two acting skills): a task per person, a face event only where the face is seen, one reaction
    per person per beat and staggered reactions, nothing within 1 s of a cut (1.5 s before the clip ends), a person's
    events 0.6 s apart, one blink word, the peak's second, hands that carry a business."""
    people = spec.get('people') or {}
    for who, rec in people.items():
        tk0 = rec.get('task') if isinstance(rec.get('task'), dict) else {}
        if tk0.get('against'):                          # 2.0: the scene engine prints "with {against} in the way"
            ae = bil(tk0['against'], 'people.%s.task.against' % who)[0] or ''
            if AGAINST_CLAUSE_EN.search(AGAINST_REL_EN.split(ae, 1)[0]) or re.match(r'^@\w+\s+\w', ae):
                note('A-AGAINST', 'people.%s.task.against' % who, '"%s" reads as a sentence: the scene engine prints '
                     '"with {against} in the way", so write a noun phrase ("her refusal last spring", "the old man\'s '
                     'worry")' % ae[:60])
    for who, rec in people.items():
        tk = rec.get('task') if isinstance(rec.get('task'), dict) else {}
        if rec.get('want') is not None and not (tk.get('tactic') and tk.get('eyes')):
            fix('A-TASK', 'people.%s.task' % who, 'a person with a `want` needs a `task` with `tactic` (what the hands do '
                'about it through the scene) and `eyes` (a job for the eyes): it prints in place of any feeling')
        elif tk.get('tactic'):
            te = bil(tk['tactic'], 'people.%s.task.tactic' % who)[0] or ''
            things = set()
            for key, pr in (spec.get('props') or {}).items():
                things |= set(re.findall(r'[a-z]{3,}', key.lower()))
                if isinstance(pr, dict) and pr.get('name') is not None:
                    things |= set(re.findall(r'[a-z]{3,}', (bil(pr['name'], 'props.name')[0] or '').lower())) - DETS
            has_thing = bool(things & set(re.findall(r'[a-z]{3,}', te.lower())) - {'the', 'his', 'her', 'and', 'its'})
            if act_kind(te) != 'hand' and not has_thing and not re.search(r'\b(?:hands?|fingers?|thumbs?|palms?|fists?)\b', te, re.I):
                note('A-HANDS', 'people.%s.task.tactic' % who, '"%s": the hands carry no business; a thing in the hands '
                     'that works the whole scene (a glass turned, notes counted) keeps the body alive' % te[:60])
    beats = fa['beats']
    raws = spec['beats']
    n = len(beats)
    dur = 0.0
    spans = []
    for b in beats:
        spans.append((dur, dur + float(b.get('t', 0))))
        dur += float(b.get('t', 0))
    blink_words, blink_zh = [], []
    for i, (b, raw) in enumerate(zip(beats, raws)):
        w = 'beats[%d]' % i
        t0, t1 = spans[i]
        last = i == n - 1
        who, to = b.get('who'), b.get('to')
        tr = b.get('turn') or {}
        lk = b.get('leak')
        lk_who = ((lk.get('who') if isinstance(lk, dict) else None) or who) if lk else None
        lis = b.get('listens') or {}
        rr = raw.get('react') if isinstance(raw.get('react'), dict) else None
        # every timed event of the beat: (second, owner, field, text, key)
        ev = []
        if b.get('by'):
            ev.append((lead_t(b['by']), who, 'by', E(b['by']), bool(b.get('peak')) and not tr))
        if tr and tr.get('t') is not None:
            ev.append((float(tr['t']), who, 'turn', E(tr.get('by')) or '', True))
        if lk:
            ev.append((lead_t({k: x for k, x in lk.items() if k != 'who'} if isinstance(lk, dict) else lk), lk_who, 'leak',
                       E({k: x for k, x in lk.items() if k != 'who'} if isinstance(lk, dict) else lk), False))
        if b.get('lands'):
            ev.append((lead_t(b['lands']), to, 'lands', E(b['lands']), False))
        if lis.get('by'):
            ev.append((lead_t(lis['by']), lis.get('who'), 'listens.by', E(lis['by']), False))
        for cl in re.split(r';', E(b.get('do')) or ''):
            m = re.match(r'^\s*at (\d+(?:\.\d+)?)\s?s\b', cl)
            if m:
                tg = re.match(r'^\s*at \d+(?:\.\d+)?\s?s,?\s*(@\w+)', cl)
                ev.append((float(m.group(1)), tg.group(1) if tg else who, 'do', cl.strip(), False))
        ev = [e for e in ev if e[0] is not None]
        # a `do` clause that repeats another act prints once (Form B): count it once
        keyed = {act_key(e[3]) for e in ev if e[2] != 'do'}
        ev = [e for e in ev if e[2] != 'do' or act_key(e[3]) not in keyed]
        # A-CUT: the model drops an event within ~1 s of a cut (render tests); the clip's last 1.5 s hold the end state
        for s, owner, k, txt, key in ev:
            room = 1.5 if (last or key) else 1.0
            if t1 - s < room - 1e-6:
                fix('A-CUT', '%s.%s' % (w, k), 'at %s s sits %.1f s before %s (%s s or more): move it earlier or give it '
                    'the next shot' % (fmt(s), t1 - s, 'the clip ends' if last else 'the cut', fmt(room)))
        # A-TIME spacing: one person's events 0.6 s apart or more
        by_owner = {}
        for s, owner, k, txt, key in ev:
            by_owner.setdefault(owner, []).append((s, k))
        for owner, xs in by_owner.items():
            xs.sort()
            for (s1, k1), (s2, k2) in zip(xs, xs[1:]):
                if s2 - s1 < 0.6 - 1e-6:
                    fix('A-TIME', w, '%s has two events %.1f s apart (%s at %s s, %s at %s s): 0.6 s or more, or one event'
                        % (owner, s2 - s1, k1, fmt(s1), k2, fmt(s2)))
        # A-REACT: one reaction per person per beat; A-UNISON: reactions of two people stagger
        reacts = []
        if rr is not None and rr.get('t') is not None:
            reacts.append((float(rr['t']), rr.get('who') or who, 'react'))
        if b.get('lands') and lead_t(b['lands']) is not None and not (rr is not None and react_slot(rr, raw) == 'lands'):
            reacts.append((lead_t(b['lands']), to, 'lands'))
        if lis.get('by') and lead_t(lis['by']) is not None:
            reacts.append((lead_t(lis['by']), lis.get('who'), 'listens'))
        seen = {}
        for s, owner, k in reacts:
            if owner in seen:
                fix('A-REACT', w, '%s reacts twice in one beat (%s and %s): one reaction per beat; give the other its own '
                    'beat' % (owner, seen[owner], k))
            seen[owner] = k
        for a in range(len(reacts)):
            for c in range(a + 1, len(reacts)):
                if reacts[a][1] != reacts[c][1] and abs(reacts[a][0] - reacts[c][0]) < 0.6 - 1e-6:
                    fix('A-UNISON', w, '%s and %s react %.1f s apart: stagger them, the nearest first, the next about a '
                        'second later' % (reacts[a][1], reacts[c][1], abs(reacts[a][0] - reacts[c][0])))
        # A-FRAME: a face event only where the face is seen
        size, back, src = beat_frame(raw)
        fo = raw.get('force') or {}
        director = src == 'force' and not fo.get('angle')
        faces = []
        for s, owner, k, txt, key in ev:
            if k == 'turn' or (k == 'by' and key):
                continue                                # the turn and the peak: A-SIZE
            fe = face_event(txt)
            if fe:
                faces.append((s, k, fe))
        for rk in ('eyes', 'body'):     # 2.1: the body's answer of a live reaction is read too
            if rr is not None and rr.get(rk) and rr.get('t') is not None:
                fe = face_event(bil(rr[rk], w + '.react.' + rk)[0] or '')     # 2.0: a head or ear channel plays medium
                if fe:
                    faces.append((float(rr['t']), 'react.' + rk, fe))
        for s, k, fe in faces:
            need = ('close', 'tight') if fe in ('mouth', 'up') else ('chest', 'close', 'tight')
            what = {'mouth': 'the mouth, lips, jaw or a laugh', 'up': 'an upward look', 'eyes': 'a face event (eyes, brows, lids, '
                    'a blink, a swallow)'}[fe]
            if back:
                fix('A-FRAME', '%s.%s' % (w, k), '%s at %s s on a back: give it a shot that sees the face' % (what, fmt(s)))
            elif size is None:
                fix('A-FRAME', '%s.%s' % (w, k), '%s at %s s and no frame: force %s, or name the size in `shot`'
                    % (what, fmt(s), ' or '.join(need)))
            elif size not in need:
                msg = '%s at %s s in a %s plays only %s (a face event plays only where the face is seen): play it with the ' \
                      'hands or the body here, or give it a %s shot' % (what, fmt(s), SIZE_WORD.get(size, size),
                                                                       'in a close-up' if 'chest' not in need else 'chest-up or closer',
                                                                       'close-up' if 'chest' not in need else 'chest-up')
                (note if director else fix)('A-FRAME', '%s.%s' % (w, k), msg + (' (a size forced with no angle is your '
                                                                                  'frame: kept)' if director else ''))
        # A-PEAK: the head's second is the act's second
        if b.get('peak') and b.get('key') is not None:
            secs = [x for x in ((float(tr['t']) if tr and tr.get('t') is not None else None), lead_t(b.get('by'))) if x is not None]
            if secs and min(abs(float(b['key']) - x) for x in secs) > 0.5:
                fix('A-PEAK', w, '`key` %s s matches no act of the peak beat (%s): the peak is the act at its `key` second'
                    % (fmt(b['key']), ', '.join('%s s' % fmt(x) for x in secs)))
        for k in ('do', 'by', 'why', 'face', 'end', 'lands'):
            blink_words += BLINK.findall(E(b.get(k)) or ''); blink_zh += ZH_BLINK.findall(Z(b.get(k)) or '')
        if tr:
            blink_words += BLINK.findall(E(tr.get('by')) or ''); blink_zh += ZH_BLINK.findall(Z(tr.get('by')) or '')
        if lk:
            blink_words += BLINK.findall(E({k: x for k, x in lk.items() if k != 'who'} if isinstance(lk, dict) else lk) or '')
        if lis.get('by'):
            blink_words += BLINK.findall(E(lis['by']) or '')
    for who, tk in (fa.get('tasks') or {}).items():
        for v in tk.values():
            blink_words += BLINK.findall(E(v) or '')
    # A-ROOM (2.0): two voices never at once; A-VOICE (advice): the drawing of the voice; A-DENSITY (advice)
    said = []
    for i, (b, raw) in enumerate(zip(beats, raws)):
        rs = raw.get('say')
        rs = [rs] if isinstance(rs, dict) else (rs or [])
        for j, s in enumerate(b.get('say') or []):
            if s.get('t') is None or not isinstance(s.get('line'), str):
                continue
            src = rs[j] if j < len(rs) and isinstance(rs[j], dict) else {}
            shape = (bil(src['shape'], 'shape')[0] if src.get('shape') is not None else '') or E(s.get('how')) or ''
            until = s.get('until') if spec.get('quick') is True else None
            said.append((float(s['t']), until if until is not None else float(s['t']) + line_window(s['line']), s.get('who') or b.get('who'),
                         'beats[%d].say[%d]' % (i, j), shape.lower()))
    said.sort()
    for a_, b_ in zip(said, said[1:]):
        if b_[0] < a_[1] - 1e-6:
            fix('A-ROOM', b_[3], 'this line starts at %s s while %s is still speaking (to %s s): two voices never at once; '
                'a cut-in is a started word in its own window right after' % (fmt(b_[0]), a_[2], fmt(round(a_[1], 2))))

    def family(sh):
        for name, pat in (('crack', r'crack|break'), ('drop', r'drop|fall|sink'), ('rise', r'\bris|lift|climb|up\b'),
                          ('lean', r'lean|hard on|stress|press'), ('catch', r'catch|caught|hitch|swallow'),
                          ('fast', r'fast|rush|tumbl'), ('fade', r'trail|fad|dies? away|dying'), ('waver', r'waver|shak|trembl|wobbl|quaver'),
                          ('cut', r'cut|bit\w* off|clipp')):
            if re.search(pat, sh):
                return name
        return None
    cracks = [x for x in said if family(x[4]) == 'crack']
    if len(cracks) > 1:
        note('A-VOICE', cracks[1][3], '%d lines crack (%s): one crack in the scene, on the line that costs most'
             % (len(cracks), ', '.join(x[3] for x in cracks)))
    last_by = {}
    for x in said:
        fam = family(x[4])
        if fam and last_by.get(x[2]) == fam:
            note('A-VOICE', x[3], '%s says two lines in a row with the same shape ("%s"): let the pitch move from line to '
                 'line' % (x[2], fam))
        last_by[x[2]] = fam
    for i, b in enumerate(beats):
        t0, t1 = spans[i]
        size = beat_frame(raws[i])[0]
        counts = {}
        for k, who_ in (('by', b.get('who')), ('turn', b.get('who')), ('lands', b.get('to'))):
            v = (b.get('turn') or {}).get('by') if k == 'turn' else b.get(k)
            if v:
                counts[who_] = counts.get(who_, 0) + 1
        lk = b.get('leak')
        if lk:
            o = (lk.get('who') if isinstance(lk, dict) else None) or b.get('who')
            counts[o] = counts.get(o, 0) + 1
        if (b.get('listens') or {}).get('by'):
            o = b['listens'].get('who')
            counts[o] = counts.get(o, 0) + 1
        keyed = {act_key(E(x) or '') for x in (b.get('by'), (b.get('turn') or {}).get('by')) if x}
        for cl in re.split(r';', E(b.get('do')) or ''):       # a timed `do` clause is an event too (once per act)
            if re.match(r'^\s*at \d+(?:\.\d+)?\s?s\b', cl) and act_key(cl) not in keyed:
                tg = re.match(r'^\s*at \d+(?:\.\d+)?\s?s,?\s*(@\w+)', cl)
                o = tg.group(1) if tg else b.get('who')
                counts[o] = counts.get(o, 0) + 1
        acts_ = [E(x) or '' for x in (b.get('by'), (b.get('turn') or {}).get('by'),
                                      ({k: v for k, v in lk.items() if k != 'who'} if isinstance(lk, dict) else lk)) if x]
        if any(LAUGH.search(x) or re.search(r'\b(?:snort|bark of a laugh|tears?\b|lower lids fill)', x, re.I) for x in acts_):
            continue                                    # a laugh ladder or a tear chain counts as one event
        for who_, c in counts.items():
            room = 3 if (size in ('close', 'tight') and t1 - t0 >= 5) else 2
            if c > room:
                note('A-DENSITY', 'beats[%d]' % i, '%s has %d events in this shot: 1-2 per person per shot (a close-up held '
                     '5 s or more can carry a third)' % (who_, c))
    # A-DIRECTION (2.0, advice): the scene direction or the speaker's task against the colour of a line
    dir_scene = bil(spec['direction'], 'direction') if spec.get('direction') is not None else (None, None)
    for i, (b, raw) in enumerate(zip(beats, raws)):
        rs = raw.get('say')
        rs = [rs] if isinstance(rs, dict) else (rs or [])
        for j, s in enumerate(b.get('say') or []):
            src = rs[j] if j < len(rs) and isinstance(rs[j], dict) else {}
            spk = s.get('who') or b.get('who')
            tk = ((people.get(spk) or {}).get('task') or {}) if isinstance((people.get(spk) or {}).get('task'), dict) else {}
            texts_en = [dir_scene[0] or ''] + [bil(tk[k], 'task')[0] or '' for k in ('tactic', 'inner') if tk.get(k)]
            texts_zh = [dir_scene[1] or ''] + [bil(tk[k], 'task')[1] or '' for k in ('tactic', 'inner') if tk.get(k)]
            how_e = (E(s.get('how')) or '').lower()
            how_z = Z(s.get('how')) or ''
            colour = (src.get('colour') or '').strip().lower() or next((c for c in COLOURS if re.search(r'\b%s\b' % c, how_e)), '')
            light = next((m.group(0) for t in texts_en for m in [DIR_LIGHT.search(t)] if m), None) or \
                next((m.group(0) for t in texts_zh for m in [ZH_DIR_LIGHT.search(t)] if m), None)
            press = next((m.group(0) for t in texts_en for m in [DIR_PRESS.search(t)] if m), None) or \
                next((m.group(0) for t in texts_zh for m in [ZH_DIR_PRESS.search(t)] if m), None)
            ws = 'beats[%d].say[%d]' % (i, j)
            if light and (colour in ('sharply', 'urgently') or re.search(r'尖锐地|急切地', how_z)):
                note('A-DIRECTION', ws, 'the direction asks for "%s" and the delivery is "%s": the model gets two pulls and '
                     'plays neither (an A/B lost on this); give the line a colour that fits the direction (warmly, '
                     'briskly, nervously) or change the direction' % (light, colour or how_z))
            elif press and (colour == 'wearily' or '疲惫地' in how_z):
                note('A-DIRECTION', ws, 'the direction asks for "%s" and the delivery is "%s": make them pull one way '
                     '(sharply, urgently, briskly), or change the direction' % (press, colour or how_z))
    if max(len(blink_words), len(blink_zh)) > 1:          # en and zh are the same blink: counted apart
        bw = blink_words if len(blink_words) >= len(blink_zh) else blink_zh
        fix('A-BLINK', 'beats', 'the word "blink" stands %d times (%s): every mention calls blinks; one named blink in the '
            'scene, "the eyes stay on him" for the rest' % (len(bw), ', '.join(bw[:4])))
    close_share(spec, fa, fix)
    tone_notes(spec, note)


HELD_EN = re.compile(r'\b(?:go(?:es)? still|stays? still|holds? still|freez\w*|frozen|motionless|and holds?|rise and hold|'
                     r'stay(?:s)? where (?:they|it) (?:are|is))\b', re.I)
HELD_ZH = re.compile(r'僵住|定住|愣住|一动不动|纹丝不动|停住不动|保持不动')


def tone_notes(spec, note):
    """2.1 (A-TONE): in a live scene a reaction that holds the body still ("her shoulders go still", "freezes") plays
    as the quiet scene's stop: give the body its answer in `react.body`, or mark the scene `tone: "quiet"`."""
    for i, raw in enumerate(spec.get('beats') or []):
        r = raw.get('react')
        if not isinstance(r, dict) or beat_tone(spec, raw) != 'live':
            continue
        for k in ('stops', 'eyes', 'body'):
            if not r.get(k):
                continue
            try:
                en, zh = bil(r[k], 'beats[%d].react.%s' % (i, k))
            except SpecError:
                continue
            m = HELD_EN.search(en or '') or HELD_ZH.search(zh or '')
            if m:
                note('A-TONE', 'beats[%d].react.%s' % (i, k), '"%s" holds the body still in a live scene (the default): '
                     'the whole body answers a cue here; name how in `react.body` ("her breath catches, she steps back"), '
                     'or mark the scene `tone: "quiet"` for the held stop' % m.group(0))


def close_share(spec, fa, fix):
    """2.1 (A-CLOSE): in a scene of 3 shots or more, 30 % of the shots or more play chest-up or closer (the size from
    Form A's `force`, else from the `shot` heading); a shot with no size counts as wider. The 2.0 A/B renders came out
    medium shot after shot, and the side with closer faces read stronger."""
    beats, raws = fa['beats'], spec['beats']
    n = len(beats)
    if n < 3:
        return
    sizes = []
    for b, raw in zip(beats, raws):
        size = beat_frame(dict(raw, force=b.get('force') or raw.get('force') or {}))[0]
        sizes.append(size)
    close = [i for i, x in enumerate(sizes) if x in FACE_SIZES]
    fight = [i for i, raw in enumerate(raws) if (raw or {}).get('type') in FIGHT_TYPES]
    need = int(CLOSE_SHARE * n - 1e-9) + 1 if (CLOSE_SHARE * n) % 1 > 1e-9 else int(round(CLOSE_SHARE * n))
    if len(close) < need:
        cand = [i for i, (b, x) in enumerate(zip(beats, sizes)) if x not in FACE_SIZES and x != 'insert' and
                (b.get('say') or b.get('leak') or b.get('lands') or b.get('listens') or b.get('turn'))]
        msg = '%d of %d shots play chest-up or closer (%s); 30 %% or more: %d. Force "chest" or "close" with a face angle ' \
              'on %s' % (len(close), n, ', '.join('beats[%d] %s' % (i, SIZE_WORD.get(x, x) if x else 'no size')
                                                for i, x in enumerate(sizes)), need,
                         ', '.join('beats[%d]' % i for i in cand[:4]) or 'the beats with a line or a face event')
        if fight:
            # the frames of a fight beat belong to the fight skill: there the share is advice
            NOTES.append(('A-CLOSE', 'beats', msg + ' [fight beats %s: their force belongs to '
                          'higgsfield-fight-choreography-skill]' % ', '.join('beats[%d]' % i for i in fight)))
        else:
            fix('A-CLOSE', 'beats', msg)


# ------------------------------------------------------------------ Form B

def sp(text):
    """seconds as Form B writes them: "at 21s" -> "at 21 s"."""
    return re.sub(r'\bat (\d+(?:\.\d+)?)s\b', r'at \1 s', text)


def strip_t(text):
    return LEAD_T.sub('', text, count=1)


def name_of(tag):
    return tag.lstrip('@').replace('_', ' ').title() if tag else ''


def cap(s):
    return s[:1].upper() + s[1:]


def split_pair(cause, lang='en'):
    """("X over Y", rest) when a cause opens with its pair."""
    if not cause:
        return None, cause
    if lang == 'en':
        m = re.match(r'^([a-z][\w\s-]* over [\w\s-]+?): (.+)$', cause)
    else:
        m = re.match(r'^([^：]{2,16})：(.+)$', cause)
    return (m.group(1), m.group(2)) if m else (None, cause)


def swap_pronoun(text, who, zh=False):
    """after someone else's event, the actor's sentence names the actor instead of opening on a pronoun."""
    if zh:
        return re.sub(r'^(\d+(?:\.\d+)?秒时)\s*(?:他们|他|她)(的)?', lambda m: '%s %s %s' % (m.group(1), who, m.group(2) or ''), text, count=1).replace('  ', ' ')
    m = re.match(r'^(at \d+(?:\.\d+)?\s?s,? )(?:(he|she|they)|(his|her|their))\b', text)
    if not m:
        return text
    return m.group(1) + (who if m.group(2) else who + "'s") + text[m.end():]


def heading(b, lang):
    fo = b.get('force') or {}
    size = SIZE_WORD.get(fo.get('size'), fo.get('size') or 'medium')
    who, to = name_of(b.get('who')), name_of(b.get('to'))
    ang = fo.get('angle')
    if lang == 'zh':
        zs = {'medium': '中景', 'chest-up': '胸部以上近景', 'close-up': '特写', 'extreme close-up': '大特写', 'insert': '插入镜头',
              'wide': '远景', 'full': '全景'}
        za = {'three_quarter': '四分之三侧面对着 %s' % b.get('who'), 'ots': '越过 %s 的肩膀拍 %s' % (b.get('to'), b.get('who')),
              'frontal': '正面对着 %s' % b.get('who'), 'deep_34': '深四分之三侧面对着 %s' % b.get('who')}
        return '%s，%s' % (zs.get(size, size), za.get(ang, '对着 %s' % b.get('who')))
    if ang == 'three_quarter':
        a = 'three-quarter on %s' % who
    elif ang == 'ots' and to:
        a = "over %s's shoulder onto %s" % (to, who)
    elif ang == 'deep_34':
        a = 'deep three-quarter on %s' % who
    elif ang == 'frontal':
        a = 'front on %s' % who
    else:
        a = 'on %s' % who
    return '%s, %s' % (size, a)


def build_form_b(spec, fa, extras, lang='en'):
    zh = lang == 'zh'

    def T(v):
        if zh:
            z = Z(v)
            return z if z is not None else E(v)
        return E(v)

    def at(s):
        return ('%s秒' % fmt(s)) if zh else ('at %s s' % fmt(s))

    beats = fa['beats']
    speech = spec.get('speech_zh', '英语') if zh else spec.get('speech', 'English')
    head = []
    lines = []
    for b in beats:
        for s in b.get('say') or []:
            if isinstance(s.get('line'), str):
                lines.append((b, s))
    if lines:
        # 2.0: the lines word for word, with no delivery: the delivery and its vocal shape print once, before the line in
        # its shot (render tests: the named voice movement plus a separate LINES block lost 4:6)
        head.append('台词 — 逐字，每句只说一次，由各自的说话人说：' if zh else 'LINES — word for word, each spoken once, by its own speaker:')
        for n, (b, s) in enumerate(lines, 1):
            st = float(s.get('t', 0))
            spk = s.get('who') or b.get('who')
            hearer = s.get('to') or (b.get('to') if spk == b.get('who') else b.get('who'))
            span = '%s–%s' % (fmt(s.get('t', 0)), fmt(round(st + line_window(s['line']), 2)))
            if zh:
                head.append(('%d · %s秒 · %s 对 %s：{%s}' % (n, span, spk, hearer, s['line'])) if hearer else
                            '%d · %s秒 · %s：{%s}' % (n, span, spk, s['line']))
            else:
                head.append(('%d · %s s · %s to %s: {%s}' % (n, span, spk, hearer, s['line'])) if hearer else
                            '%d · %s s · %s: {%s}' % (n, span, spk, s['line']))
    acting = []
    order = []
    for b in beats:
        for who in (b.get('who'), b.get('to')):
            if who and who not in order:
                order.append(who)
    for who in (spec.get('people') or {}):
        if who not in order:
            order.append(who)
    leaks = {}
    for i, b in enumerate(beats):
        lk = b.get('leak')
        if lk and i not in extras.get('react_leaks', ()):
            leaks[(lk.get('who') if isinstance(lk, dict) else None) or b.get('who')] = lead_t(lk)
    tasks = fa.get('tasks') or {}
    # 2.0: one living paragraph per person, with no word of the method and no feeling label (render tests): what they
    # need, the business the hands carry (with the unsaid thought as its cause), a job for the eyes, the fact they keep
    for who in order:
        parts = []
        tk = tasks.get(who) or {}
        if who in (fa.get('want') or {}):
            wv = T(fa['want'][who])
            if zh:
                parts.append('%s 一心%s' % (who, wv if wv.startswith('想') else '想' + wv))
            elif re.match(r'^to\s', wv):
                parts.append('%s needs %s' % (who, wv))
            else:
                parts.append('%s is after %s' % (who, wv))
        if tk.get('tactic'):
            tt = T(tk['tactic'])
            if tk.get('inner'):
                tt += ('（%s）' % T(tk['inner'])) if zh else ' (%s)' % T(tk['inner'])
            parts.append(tt if zh else cap(tt))
        if tk.get('eyes'):
            parts.append(('%s 的眼睛：%s' % (who, T(tk['eyes']))) if zh else "%s's eyes: %s" % (who, T(tk['eyes'])))
        vc = ((spec.get('people') or {}).get(who) or {}).get('voice')
        if vc is not None:                             # 2.0: the voice line prints in Form B too
            ve, vz = bil(vc, 'people.%s.voice' % who)
            parts.append(('%s 的声音：%s' % (who, (vz or ve).rstrip('。'))) if zh else "%s's voice: %s" % (who, ve.rstrip('.')))
        if who in (fa.get('hides') or {}):
            h = T(fa['hides'][who])
            h = re.sub(r'^that\s+', '', h) if not zh else h
            if who in leaks and leaks[who] is not None:
                parts.append(('%s 心里压着一件事：%s；只在%s露出一次' % (who, h, at(leaks[who]))) if zh else
                             '%s keeps one fact back: %s; it shows once, %s' % (who, h, at(leaks[who])))
            else:
                parts.append(('%s 心里压着一件事：%s' % (who, h)) if zh else '%s keeps one fact back: %s' % (who, h))
        if parts:
            acting.append(('。'.join(parts) + '。') if zh else ('. '.join(parts) + '.'))
    if spec.get('direction') is not None:
        de, dz = bil(spec['direction'], 'direction')
        d = (dz or de) if zh else de
        acting.append(d if re.search(r'[.。!?]$', d) else d + ('。' if zh else '.'))
    note = spec.get('note')
    if note is not None:
        ne, nz = bil(note, 'note')
        acting.append((nz or ne) if zh else ne)
    pk = next((b for b in beats if b.get('peak')), None)
    if pk is not None:
        key = pk.get('key')
        tr = pk.get('turn') or {}
        by_t = lead_t(pk.get('by')) if pk.get('by') else None
        use_turn = tr and tr.get('t') is not None and (key is None or by_t is None or
                                                       abs(float(key) - float(tr['t'])) <= abs(float(key) - by_t))
        if use_turn:                                   # 2.0: the act nearest to `key` (the turn, or the beat's `by`)
            act, sec = T(tr.get('by')), tr.get('t')
        else:
            act, sec = strip_t(T(pk.get('by')) or ''), (key if key is not None else lead_t(pk.get('by')))
            if zh:
                act = re.sub(r'^\d+(?:\.\d+)?秒时\s*', '', act)
        if act:
            acting.append(('高潮在%s：%s。' % (at(sec), act)) if zh else 'The peak, %s: %s.' % (at(sec), act))
    acting.append('每个人从头到尾演一条连贯的线；心里的东西只通过他们做的事露出来，一次一个反应，按真人的速度。' if zh else
                  'Each person plays one unbroken line through the whole clip; what they feel shows only in what they do, '
                  'one reaction at a time, at real human speed.')
    if lines:
        acting.append('每句台词只说一次，由各自的说话人说；听的人嘴闭着。' if zh else
                      "Each line is spoken once, by its own speaker; the listener's mouth stays closed.")
    head.append(('表演 —' if zh else 'ACTING —') + '\n' + '\n'.join(acting))
    sound = []
    if spec.get('sound') is not None:
        se, sz = bil(spec['sound'], 'sound')
        sound.append(((sz or se) + '，贯穿每个镜头') if zh else se + ', under every shot')
    for b in beats:
        if b.get('sfx'):
            sound.append(T(b['sfx']) if zh else sp(T(b['sfx'])))
    if sound:
        head.append(('声音 — ' + '；'.join(sound) + '。') if zh else 'SOUND — ' + '; '.join(sound) + '.')
    props = []
    for th, p in (fa.get('props') or {}).items():
        rows = p.get('states') or []
        if not rows:
            continue
        ne, nz = extras['prop_names'].get(th, ('the ' + th.replace('_', ' '), None))
        bits = []
        for k, r in enumerate(rows):
            look, where = T(r[0]), T(r[3])
            if zh:
                bits.append('%s，%s，%s' % (look, where, ('到%s秒' % fmt(r[2])) if k == 0 else ('从%s秒起' % fmt(r[1]))))
            else:
                bits.append('%s, %s %s' % (look, where, ('to %s s' % fmt(r[2])) if k == 0 else ('from %s s' % fmt(r[1]))))
        props.append(('%s：%s' % (nz or ne, '；'.join(bits))) if zh else '%s: %s' % (ne, '; '.join(bits)))
    if props:
        head.append(('道具 — ' + '。'.join(props) + '。') if zh else 'PROPS — ' + '. '.join([props[0]] + [cap(x) for x in props[1:]]) + '.')
    shots = []
    for i, (b, (shown, tp)) in enumerate(zip(beats, extras['pairs'])):
        a0, a1 = extras['spans'][i]
        # 2.0: no service opener (the scene engine has it off by default): shots from 1, the first from 0 s
        src = spec['beats'][i]
        hd = src.get('shot')
        if hd is not None:
            he, hz = bil(hd, 'beats[%d].shot' % i)
            hd = (hz or he) if zh else he
        else:
            hd = heading(b, lang)
        title = ('镜头 %d · %s–%s秒 · %s' % (i + 1, fmt(a0), fmt(a1), hd)) if zh else 'SHOT %d · %s–%s s · %s' % (i + 1, fmt(a0), fmt(a1), hd)
        who, to = b.get('who'), b.get('to')
        events = []   # (second, order, text, lower-case-able)
        dz = T(b.get('do')) or ''
        start, after = [], []
        for cl in [c.strip() for c in re.split(r'[;；]', dz) if c.strip()]:
            m = re.match(r'^at (\d+(?:\.\d+)?)\s?s\b', cl) if not zh else re.match(r'^(\d+(?:\.\d+)?)秒时', cl)
            if m:
                tg = re.match(r'^(?:at \d+(?:\.\d+)?\s?s|\d+(?:\.\d+)?秒时)\s*(@\w+)', cl)
                events.append((float(m.group(1)), 3, cl, True, tg.group(1) if tg else who))
            elif re.match(r'^(?:after (?:her|his|their|the) line|说完)', cl, re.I):
                after.append(cl)
            else:
                start.append(cl)
        why_e = T(b.get('why'))
        pair_txt = None                                  # 2.0: a pair is never printed
        if b.get('by'):
            by = T(b['by'])
            events.append((lead_t(b['by']) or a0, 1, by + (('（%s）' % why_e) if zh and why_e else (' (%s)' % why_e) if why_e else ''), True, who))
        tr = b.get('turn') or {}
        if tr:
            cause = T(tr.get('cause')) or ''
            p, rest = None, cause
            tt = tr.get('t') if tr.get('t') is not None else a0      # a turn with no second: A-TIME asks for it
            if zh:
                txt = '%s，%s%s（%s）' % (at(tt) + '时', (p + '，') if p else '', T(tr.get('by')), rest)
            else:
                txt = 'at %s s%s %s (%s)' % (fmt(tt), (', %s,' % p) if p else '', T(tr.get('by')), rest)
            events.append((float(tt), 2, txt, True, who))
        lk = b.get('leak')
        if lk:
            lwho = lk.get('who') if isinstance(lk, dict) else None
            txt = T({k: x for k, x in lk.items() if k != 'who'} if isinstance(lk, dict) else lk)
            if lwho and lwho not in txt:
                txt = ('%s：%s' % (lwho, txt)) if zh else ('%s: %s' % (lwho, txt))
            events.append((lead_t(lk), 4, txt, not lwho, lwho or who))
        if b.get('lands'):
            events.append((lead_t(b['lands']), 5, ('落在 %s 身上：%s' % (to, T(b['lands']))) if zh else 'It lands on %s: %s' % (to, T(b['lands'])), False, to))
        lis = b.get('listens') or {}
        if lis.get('by'):
            wz = T(lis.get('wants')) if lis.get('wants') else ''
            if zh:
                txt = '%s 听着：%s%s' % (lis['who'], T(lis['by']), ('（%s）' % wz) if wz else '')
            else:
                txt = '%s, listening: %s%s' % (lis['who'], T(lis['by']), (' (%s)' % wz) if wz else '')
            events.append((lead_t(lis['by']), 6, txt, False, lis['who']))
        for s in b.get('say') or []:
            if not isinstance(s.get('line'), str):
                continue
            st = float(s.get('t', a0 + 1))
            spk = s.get('who') or who
            span = '%s–%s' % (fmt(s.get('t', st)), fmt(round(st + line_window(s['line']), 2)))
            if zh:
                txt = '%s秒 · 用%s，%s，%s 说：{%s}' % (span, speech, T(s.get('how')) or '', spk, s['line'])
            else:
                txt = '%s s · In %s, %s, %s says: {%s}' % (span, speech, T(s.get('how')) or '', spk, s['line'])
            events.append((st, 0, txt, False, spk))
        events.sort(key=lambda e: (e[0], e[1]))
        # one event per text: a `do` clause that repeats an act is printed once
        seen, uniq = set(), []
        for e in events:
            k = act_key(e[2])                           # 2.0: the cause and the subject aside
            if k in seen:
                continue
            seen.add(k)
            uniq.append(e)
        last_line = max([n for n, e in enumerate(uniq) if e[1] == 0] or [-1])
        if after:
            ins = [(None, 7, cap(c) if not zh else c, False, who) for c in after]
            uniq = uniq[:last_line + 1] + ins + uniq[last_line + 1:] if last_line >= 0 else uniq + ins
        lead = who or ''
        if to:
            lead += ' → ' + to
        if pair_txt:
            lead += ' — ' + pair_txt
        if b.get('face'):
            lead += ('，' if zh else ', ') + T(b['face'])
        prev = who
        for n, e in enumerate(uniq):
            if e[4] and prev and e[4] != prev and e[1] in (1, 2, 3, 4):
                uniq[n] = e[:2] + (swap_pronoun(e[2], e[4], zh),) + e[3:]
            if e[1] != 7:
                prev = e[4]
        body = []
        if start:
            body.append(('；'.join(start) + '。') if zh else sp('; '.join(start)) + '.')
        for n, e in enumerate(uniq):
            txt = sp(e[2]) if not zh else e[2]
            if n == 0:
                sep = '：' if zh else ':'
                if e[1] == 0 or not e[3]:
                    sep = '。' if zh else '.'
                body.append(lead + sep + ('' if zh else ' ') + (txt if (e[3] and not zh) else txt) + ('。' if zh else '.'))
            else:
                body.append((txt if zh else cap(txt)) + ('。' if zh else '.'))
        if not uniq:
            body.append(lead + ('。' if zh else '.'))
        if b.get('end'):                               # 2.0: the end state closes the shot (it was Form A only)
            et = T(b['end'])
            last_shot = i == len(beats) - 1
            if zh:
                body.append(('最后一格：' if last_shot else '到切点时：') + et.rstrip('。') + '。')
            else:
                body.append(('The last frame: ' if last_shot else 'To the cut: ') + sp(et).rstrip('.') + '.')
        para = ('' if zh else ' ').join(body)
        para = para.replace('}.', '}').replace('}。', '}')
        # 2.0: nothing after a closing brace on its line (it gets spoken): what follows a line starts a new line
        para = re.sub(r'\}[ \t]*(?=[^\s])', '}\n> ', para)
        shots.append(title + '\n> ' + para)
    intro = ('头部段落放在提示词靠前的位置；每个镜头的段落放进该镜头，跟在构图之后。' if zh else
             "The head block sits near the top of the prompt; each shot's paragraph goes inside that shot, after its framing.")
    return intro + '\n\n```\n' + '\n'.join(head) + '\n```\n' + '\n\n'.join(shots) + '\n'


# ------------------------------------------------------------------ the command

ZH_SKIP_KEYS = {'id', 'title', 'speech', 'speech_zh', 'line', 'who', 'to', 'with', 'thing', 'type', 'colour', 'act', 'cause',
                'shape', 'zh', 'key', 'peak', 'size', 'angle', 'over', 'vo', 'holder', 'shot', 'pair', 'tone'}


def english_only(spec):
    """2.0: the fields that print and hold no Chinese side (a `--lang zh` build prints them in English)."""
    found = []

    def walk(v, path, key):
        if isinstance(v, dict):
            if set(v) <= {'en', 'zh'} and 'en' in v:
                if not v.get('zh'):
                    found.append(path)
                return
            for k, x in v.items():
                walk(x, '%s.%s' % (path, k) if path else k, k)
        elif isinstance(v, list):
            strs = [x for x in v if isinstance(x, str)]
            if v and len(strs) == len(v) and len(v) <= 2:
                if key not in ZH_SKIP_KEYS and (len(v) == 1 or not CJK.search(v[1])):
                    found.append(path)                 # ["en"] or ["en", "en"]: no Chinese side
            elif len(v) in (2, 3) and isinstance(v[0], (int, float)) and not isinstance(v[0], bool) and \
                    all(isinstance(x, str) for x in v[1:]):
                if len(v) == 2 or not CJK.search(v[2]):
                    found.append(path)                 # [t, "en"]: a timed act with no zh
            elif len(v) == 4 and isinstance(v[1], (int, float)):
                for i in (0, 3):
                    walk(v[i], '%s[%d]' % (path, i), key)   # a prop state row
            else:
                for i, x in enumerate(v):
                    walk(x, '%s[%d]' % (path, i), key)
        elif isinstance(v, str) and key not in ZH_SKIP_KEYS and re.search(r'[A-Za-z]{3}', v) and not CJK.search(v):
            found.append(path)
    walk(spec, '', '')
    return found


FIGHT_TYPES = ('hit',)
FIGHT_FIELDS = ('do', 'by', 'why', 'force')
FIGHT_CODES = ('A-SIZE', 'A-FRAME', 'A-TIME', 'A-CUT', 'A-METHOD', 'A-LIT', 'A-WORD', 'A-FACE', 'A-SMILE', 'A-UNISON', 'A-LANG')


HARD_CODES = ('A-LINE', 'A-LANG')     # the builder could not read the field: these stop in every mode


def rewrite_mode(spec=None):
    """cd 1.2.6: 'advise' or 'fix' for a run of this script alone (the scene engine passes its own mode to build())."""
    v = spec.get('rewrite') if isinstance(spec, dict) else None
    if isinstance(v, str) and v.strip().lower() in ('advise', 'fix'):
        return v.strip().lower()
    env = (os.environ.get('SCENE_REWRITE') or '').strip().lower()
    if env in ('advise', 'fix'):
        return env
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        with open(os.path.join(here, '..', '..', 'cinedance-scene', 'scripts', 'engine_defaults.json'), encoding='utf-8') as f:
            d = str(json.load(f).get('rewrite') or '').strip().lower()
    except (OSError, ValueError):
        d = ''
    return d if d in ('advise', 'fix') else 'fix'


def fight_owned_to_notes(spec, fixes):
    """2.0: a fight beat (`type` hit, from higgsfield-fight-choreography-skill) keeps its own `do`, `by`, `why` and
    `force` when the fight merges the acting back: what this builder finds there is advice (NOTE), the fight's own lint
    decides. The acting fields of that beat (leak, lands, listens, turn, say, react) still block."""
    beats = spec.get('beats') or []
    keep = []
    for code, where, msg in fixes:
        m = re.match(r'^beats\[(\d+)\](?:\.(\w+))?', where)
        named = re.findall(r'\b(by|do|turn|leak|lands|listens\.by|react\.eyes|react)\b at \d', msg)
        owned = m and (m.group(2) in FIGHT_FIELDS if m.group(2) else all(x in FIGHT_FIELDS for x in named))
        if m and code in FIGHT_CODES and int(m.group(1)) < len(beats) and \
                (beats[int(m.group(1))] or {}).get('type') in FIGHT_TYPES and owned:
            NOTES.append((code, where, msg + ' [a fight beat: its do, by, why and force belong to '
                                            'higgsfield-fight-choreography-skill, which keeps them on the merge]'))
        else:
            keep.append((code, where, msg))
    return keep


def build(spec, lang='en'):
    """(form_a, form_b, fixes) from a compact spec (a dict). Raises SpecError on a spec that does not parse."""
    fa, extras = build_form_a(spec)
    fixes = list(extras.get('fixes') or []) + lint(spec, fa)
    NOTES.extend(extras.get('notes') or [])
    fixes = fight_owned_to_notes(spec, fixes)
    if lang == 'zh':
        eo = english_only(spec)
        if eo:
            NOTES.append(('A-LANG', 'spec', '%d field(s) have no Chinese side and print in English in this build: %s'
                          % (len(eo), ', '.join(eo[:6]) + (' …' if len(eo) > 6 else ''))))
    fb = build_form_b(spec, fa, extras, lang)
    return fa, fb, fixes


def form_a_out(fa):
    """2.0: Form A as the scene engine reads it: `say[].to` is for Form B only (the engine drops it with F-SCHEMA)."""
    o = json.loads(json.dumps(fa))
    for b in o.get('beats') or []:
        for s in b.get('say') or []:
            if 'until' not in s:  # Quick keeps listener and timing together in Form A
                s.pop('to', None)
    return o


def main(argv):
    args = list(argv)
    opts = {'--form': 'ab', '--lang': 'en', '--out': None}
    for k in list(opts):
        if k in args:
            i = args.index(k)
            if i + 1 >= len(args):
                print('ERROR: %s needs a value' % k, file=sys.stderr)
                return 2
            opts[k] = args[i + 1]
            del args[i:i + 2]
    check = '--check' in args
    args = [a for a in args if a != '--check']
    if len(args) != 1 or opts['--form'] not in ('a', 'b', 'ab') or opts['--lang'] not in ('en', 'zh'):
        print(__doc__.strip())
        return 2
    try:
        with open(args[0], encoding='utf-8') as fh:
            spec = json.load(fh)
        fa, fb, fixes = build(spec, opts['--lang'])
    except (OSError, ValueError, SpecError) as e:
        print('ERROR: %s' % e, file=sys.stderr)
        return 2
    advice = []
    if fixes and rewrite_mode(spec) == 'advise':
        # cd 1.2.6: a rule of craft is advice; the acting is built as written. A field that could not be read still stops.
        advice = [f for f in fixes if f[0] not in HARD_CODES]
        fixes = [f for f in fixes if f[0] in HARD_CODES]
    if fixes:
        print('FIXES (%d)' % len(fixes))
        for code, where, msg in fixes:
            print('FIX %s %s: %s' % (code, where, msg))
        return 2
    if advice:
        print('ADVICE (%d) · the acting is built as written; each line is a rule this builder would have stopped on'
              % len(advice), file=sys.stderr)
        for code, where, msg in advice:
            print('ADVICE %s %s: %s' % (code, where, msg), file=sys.stderr)
    for code, where, msg in NOTES:
        print('NOTE %s %s: %s' % (code, where, msg), file=sys.stderr)
    if check:
        print('%s · %d beats · %d lines' % (('BUILT AS WRITTEN · %d advice' % len(advice)) if advice else 'CLEAN',
                                            len(fa['beats']), sum(len(b.get('say') or []) for b in fa['beats'])))
        return 0
    text_a = json.dumps(form_a_out(fa), ensure_ascii=False, indent=1)
    if opts['--out']:
        os.makedirs(opts['--out'], exist_ok=True)
        stem = spec.get('id') or os.path.splitext(os.path.basename(args[0]))[0]
        pa = os.path.join(opts['--out'], stem + '.form_a.json')
        pb = os.path.join(opts['--out'], stem + ('.form_b.zh.txt' if opts['--lang'] == 'zh' else '.form_b.txt'))
        if 'a' in opts['--form']:
            with open(pa, 'w', encoding='utf-8') as fh:
                fh.write(text_a + '\n')
            print('Form A: %s' % pa)
        if 'b' in opts['--form']:
            with open(pb, 'w', encoding='utf-8') as fh:
                fh.write(fb)
            print('Form B: %s' % pb)
        return 0
    if 'a' in opts['--form']:
        print(text_a)
    if opts['--form'] == 'ab':
        print()
    if 'b' in opts['--form']:
        print(fb, end='')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
