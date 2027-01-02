"""Build a location-card prompt from a small spec, deterministically, then lint it. Standard library only.

usage: python3 scripts/card_build.py SPEC.json [--out DIR] [--quiet] [--plan]
    SPEC.json holds one spec or a list of specs. Without --out the prompt prints to stdout; with --out every card is
    written to DIR/<id>.txt. One lint line per card (card_lint.py); exit 1 when a card fails, 2 on a bad spec (one SPEC
    line: a missing field, a wrong type, an id that is not a plain file name, a file that is not JSON).
    An edit spec (it has "base" and "change") builds the edit prompt for a second state of a card: one change.
    --plan also writes a passage's plan skeleton for the video skill (DIR/<id>.plan.json, or stdout): set-ups from both
    ends and from a side, all on one side of the action line.

One map drives the plan and the master. plate_art supplies a separate photographic treatment.
Explicit finish=legacy reconstructs 1.6 cards. The default finish is scenecraft."""
import json
import math
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import card_lint  # noqa: E402
import plate_art

KINDS = ('room', 'hall', 'passage', 'street', 'exterior', 'nature', 'other_world', 'vehicle')
STYLES = {  # style -> the register sentence's words; any style but "natural" takes the designed palette
    'natural': None,
    'neon noir': 'neon noir chiaroscuro',
    'retro-futurist': 'retro-futurist production design',
    'pastel': 'pastel production design',
    'sci-fi': 'bold science-fiction production design',
    'mythic': 'bold mythic production design',
}
REGISTERS = ('noir chiaroscuro', 'naturalistic cinematography', 'restrained prestige drama', 'intimate domestic realism',
             'monumental atmospheric light', 'sun-struck naturalism')
REQUIRED = ('id', 'kind', 'place', 'hour', 'weather', 'left', 'centre', 'right', 'landmarks', 'light', 'air', 'palette',
            'mood')
LIGHT_REQUIRED = ('name', 'colour', 'from', 'covers', 'dark')

# ---- the fixed sentences: softness, tone, falloff, film and the closing paragraph, word for word on every card ----
# the view in stills words: where it stands and how wide the frame is, never the device or its numbers
WIDE = ('The frame takes in a wide view, about {fov} degrees from side to side, with straight verticals and a straight '
        'horizon, every line straight right out to its edges.')
FOCUS = 'Focus sits on {focus}; the near {near} is soft and the far {far} melts into soft {haze}.'
# open ground (pebbles, rubble, ferns, cracked clay) drew crisp in the near foreground: nature and other worlds blur it
FOCUS_GROUND = ('Focus sits on {focus}; the near {near} falls into a soft, smooth blur where small stones, grit and leaves '
                'melt together, and the far {far} melts into soft {haze}.')
CLIP = 'a {quality} {colour} light whose core clips to pure white'
FALLOFF = 'its light falls off fast into the dark'
DEEP = 'and the shadows stay deep, holding only a trace of detail.'
SHARE = {'night': 'about two thirds of the frame is near-black', 'dim': 'about half the frame is dark',
         'day': 'about a third of the frame stands in deep shade'}
HOLD = {'night': 'Darkness holds', 'dim': 'Deep shadow holds', 'day': 'Deep, cool shade holds'}
LOCAL = 'Every material keeps its own local colour; the {colour} of {name} stays local to its source and falls off with its light.'
MUTED = 'The palette is muted: {colours}.'
DESIGNED = 'The palette is bold and designed, each colour laid in broad, soft, matte fields: {colours}.'
TONE = {'night': 'A dim, low-key frame with low, soft contrast',
        'dim': 'A dim, low-key frame with low, soft contrast',
        'day': card_lint.DAY_TONE[0].upper() + card_lint.DAY_TONE[1:]}
MATTE = '; the materials are matte, with soft edges and barely visible texture.'
TEXTURE = 'Every texture stays soft and matte: soft edges, gentle micro-contrast, surfaces that read by tone and shape.'
# a white place by day (snow, whitewash, salt, cloud) comes back high-key whatever the wording: the spec moves the hour
WHITE = re.compile(r'\b(snow\w*|whitewash\w*|salt|ice|icebergs?|glaciers?|clouds|spray|chalk)\b')
LONG_CABIN_WARN = ('a long cabin comes back looking straight down the aisle in about half the draws whatever the wording: '
                   'ask for 4 draws in one request and keep a three-quarter one')
PASSAGE_WARN = ('a narrow interior along a line ("%s") draws best as kind passage: one-point down its length, the walls '
                'on both sides; a street adds shopfronts, a room or hall its corner form')
CLOSED_WARN = ('closed: false on the inside of a hull or an enclosed vehicle: Seedream draws such a space open underneath; '
               'keep the closed-all-round sentence unless the place is open')
WHITE_DAY = ('a white place by day comes back high-key (mean luma 0.43, dark share 11%% on eight test cards): set the hour '
             'to dusk, night or a low sun against the camera to keep it low-key (%s)')
REGISTER = 'Carry {register} through the image.'
FILM = ('Photographed on ' + card_lint.FILM + ': fine organic grain, gentle halation around {name}, soft roll-off into '
        'the highlights, deep blacks that keep a trace of detail, natural colour.')
# the closing paragraph says in positive words what the place IS: empty, blank-surfaced, three-quarter, one light
EMPTY = ('The {short} stands empty and still, waiting for its people{also}: {seats}every person and animal is elsewhere, '
         'every shape in it belongs to the place itself, and {glass}.')
SEATS = "every seat is empty, the driver's seat included, "
SEATS_PASSAGE = 'every seat, berth and bench is empty, '
SEATED = re.compile(r'\b(seats?|benches|bench|berths?|bunks?|stools?)\b')
GLASS = {'nature': 'the far distance stands just as empty', 'other_world': 'the far distance stands just as empty',
         'vehicle': 'its windows, mirrors and glass reflect only the empty place and its light'}
GLASS_BUILT = 'its windows, doors and glass reflect only the empty place and its light'
BLANK = ('Every surface carries plain, unmarked material: bare walls, blank boards, plain glass, every {signs} a blank '
         'field of one flat colour.')
BLANK_SIGNS = 'sign, plate and label'
BLANK_STREET = 'sign, street-name plate, number plate and label'
BLANK_LAND = 'Every surface stays bare, natural and unmarked: plain stone, plain wood, plain ground.'
SQUARE = 'The view stays three-quarter and asymmetrical, every line running away at an angle.'
SQUARE_ROOM = 'Both walls run away from the corner at an angle; the view stays three-quarter and asymmetrical.'
# a passage (corridor, keel catwalk, carriage aisle, ship passage) is one-point down its length, the far end off centre
SQUARE_PASSAGE = ('The view stays three-quarter and asymmetrical: the far end small and off centre on the {third} third, the '
                  'near {enter} side large at the {enter} edge.')
# the inside of a hull or an enclosed vehicle comes back open underneath unless the card closes it (an airship keel drew
# its bottom open to the sky); the card says the space is closed all round, in positive words
CLOSED = 'The {short} is closed all round: its floor, its ceiling and its walls close it underneath, overhead and on every side{only}.'
CLOSED_ONLY = ', and the outside shows only through {openings}'
OPENINGS = re.compile(r'\b(windows?|portholes?|hatch(?:es)?|skylights?|scuttles?)\b')
OPENING_PLURAL = {'window': 'windows', 'porthole': 'portholes', 'hatch': 'hatches', 'skylight': 'skylights',
                  'scuttle': 'scuttles'}
HULL = re.compile(r'\b(hulls?|fuselages?|airships?|zeppelins?|dirigibles?|gondolas?|ships?|boats?|submarines?|keels?|'
                  r'aircraft|airliners?|planes?|carriages?|trains?|trams?|buses|bus|coaches|coach|liners?|steamers?|'
                  r'ferr(?:y|ies)|yachts?|vessels?|spacecraft|capsules?)\b')
# shopfront fascias and street-name plates belong to a street, or an exterior that names a shop; "bar" in a room (a drinks
# bar, a lounge bar) is a counter
SHOP_WORDS = re.compile(r'\b(shopfronts?|shops?|fascias?|signs?|kiosks?|caf[eé]s?|bars?|pubs?|storefronts?|diners?)\b'
                        r'(?! of\b)(?<!\biron bars)(?<!\bsteel bars)')
LOOK = ('One light source, {name}, lights the whole place: every shadow keeps its depth, out-of-focus lights stay small '
        'and round, every tone stays natural, as the film records it, and every edge stays soft.')
# a slot that names the card's viewpoint as "the camera" or "the lens" says "the viewpoint" in the card
VIEWPOINT = re.compile(r'\bthe (?:camera|lens)\b', re.I)
SIGNS = 'Every shopfront fascia and every sign is a plain board of one flat colour.'
OTHER_REAL = 'It is a location photograph of a real place: real grain, real dust and weathering on every surface.'

# per kind: view width (spec mm), viewpoint height in metres, degrees off the main line, near edge, far part, what the far
# part melts into
KIND = {
    'room': (24, '1.6', 'forty-five', 'edge of the frame', 'corner', 'shadow'),
    'hall': (24, '1.8', 'forty', 'edge of the frame', 'end of the hall', 'shadow'),
    'passage': (24, '1.6', None, 'edge of the frame', 'end', 'shadow'),
    'vehicle': (24, '1.1', 'forty-five', 'door frame', 'world beyond the windows', 'bokeh'),
    'street': (28, '1.7', 'thirty-five', 'foreground', 'distance', 'haze'),
    'exterior': (28, '2', 'forty', 'foreground', 'distance', 'haze'),
    'nature': (32, '1.7', 'thirty-five', 'foreground', 'distance', 'haze'),
    'other_world': (28, '1.7', 'thirty-five', 'foreground', 'distance', 'haze'),
}
FOV = {20: 84, 24: 74, 28: 65, 32: 59, 35: 54}
GROUND = {'room': 'floor', 'hall': 'floor', 'passage': 'floor', 'vehicle': 'ground', 'street': 'asphalt', 'exterior': 'ground',
          'nature': 'ground', 'other_world': 'ground'}
INTERIOR = ('room', 'hall', 'passage', 'vehicle')
# a narrow interior along a line written as a street or a room: kind passage draws it
PASSAGE_WORDS = re.compile(r'\b(corridors?|passages?|passageways?|catwalks?|gangways?|aisles?|keels?|hallways?|tunnels?)\b')
# an era that is a decade or a century reads as an adjective in front of the place ("a real 1930s control car"); any other
# era is a short clause of its own, never glued to the last noun of the place ("with windows all round in the 1930s")
DECADE = re.compile(r'^(?:in\s+)?(?:the\s+)?((?:early|mid|late)[- ])?(\d{2,4}0s|\d{1,2}(?:st|nd|rd|th)[- ]century)$', re.I)
# what is left of light.from after the source's own words are cut: only these words is nothing left
FILLER = {'the', 'a', 'an', 'of', 'on', 'in', 'at', 'by', 'from', 'to', 'its', 'and', 'with', 'into', 'along', 'over',
          'under', 'above', 'below', 'across', 'beside', 'near', 'halfway', 'just'}
NIGHT = re.compile(r'\b(night|nighttime|night-time|tonight|midnight|before dawn|small hours|after dark|starry|stars|starlit|'
                   r'starlight)\b')
DIM = re.compile(r'\b(dawn|dusk|twilight|sunset|sunrise|evening|blue hour|golden hour|first light|last light|nightfall|daybreak)\b')
DAYW = re.compile(r'\b(noon|midday|afternoon|morning|day|daytime)\b')
# a clock hour: "at 3 a.m.", "at 11 pm", "at nine in the morning", "at five in the evening", "eleven at night", "23:00"
NUMBERS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
           'eleven': 11, 'twelve': 12}
CLOCK = re.compile(r'\b(\d{1,2}|' + '|'.join(NUMBERS) + r')(?:[:.]\d{2})?\s*(?:o[\'’]clock\s*)?'
                   r'(a\.?\s?m\b\.?|p\.?\s?m\b\.?|in the morning|in the afternoon|in the evening|at night)')
CLOCK24 = re.compile(r'\b([01]?\d|2[0-3]):[0-5]\d\b')
DARK = ('day', 'dim', 'night')
# a long cabin (bus, tram, carriage, van) comes back looking straight down the aisle in about half the draws, whatever the
# wording (five wordings, 24 draws): the builder warns, and the card takes four draws
LONG_CABIN = re.compile(r'\b(bus|trolleybus|minibus|coach|tram|streetcar|carriage|train|subway|metro|wagon|railcar|'
                        r'(?:sleeper|dining|buffet|restaurant|passenger|subway|metro|tram|train|rail|baggage|mail) car|'
                        r'van|campervan|camper|motorhome|motor home|rv|caravan|limousine|limo|ambulance|'
                        r'airliner|aircraft|plane|aeroplane|airplane|jet|jetliner|fuselage)\b')
# a compartment, a cockpit or a driver's cab is short whatever it belongs to
SHORT_CABIN = re.compile(r'\b(compartments?|cockpits?|flight deck|cabs?|wheelhouse)\b')


def _long_cabin(spec):
    p = str(spec.get('place', '')).lower()
    return bool(LONG_CABIN.search(p)) and not SHORT_CABIN.search(p)
LIGHT_WORDS = re.compile(r'\b(lamps?|lanterns?|candles?|bulbs?|torch(?:es)?|neon|spotlights?|floodlights?|headlights?)\b')
# the part that burns inside a named housing is the same source ("the bulb of the desk lamp", "the lantern and its candle")
HOUSED = {'bulb': ('lamp', 'lantern', 'torch', 'spotlight', 'floodlight', 'headlight'), 'candle': ('lantern',)}
# fields that hold one phrase of text, and the fields of the light and the view
TEXT_FIELDS = ('id', 'kind', 'place', 'hour', 'weather', 'left', 'centre', 'right', 'air', 'mood', 'region', 'era', 'ground',
               'focus', 'clear', 'clear_m', 'floor', 'short', 'what', 'register', 'style', 'key')
LIST_FIELDS = ('landmarks', 'palette', 'also_empty', 'traces')
FILE_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]*')
DOORLIKE = re.compile(r'\b(doors?|doorways?|hatch(?:es)?|openings?|tailgates?|boot|trunk|gates?|ramps?|hatchback|curtains?|'
                      r'lids?|flaps?|archways?)\b', re.I)


class SpecError(ValueError):
    pass


def _t(s):
    """A slot value: one line, no trailing full stop; "the camera" and "the lens" (the card's viewpoint) read "the
    viewpoint"."""
    return VIEWPOINT.sub('the viewpoint', re.sub(r'\s+', ' ', str(s)).strip().rstrip('.').strip())


def _cap(s):
    return s[:1].upper() + s[1:]


def _join(items):
    items = [_t(i) for i in items if _t(i)]
    return items[0] if len(items) == 1 else ', '.join(items[:-1]) + ' and ' + items[-1]


def _words(s):
    return [re.sub(r"[^\w'’-]", '', w).lower() for w in s.split()]


def dedup(text, against):
    """`text` with every run of three words or more that `against` already holds cut out, longest first; '' when only
    small words are left ("halfway along the corridor, on the ceiling halfway along the corridor" was the bug)."""
    have = ' %s ' % ' '.join(_words(against))
    toks = text.split()
    while True:
        hit = next(((i, n) for n in range(len(toks), 2, -1) for i in range(len(toks) - n + 1)
                    if ' %s ' % ' '.join(_words(' '.join(toks[i:i + n]))) in have), None)
        if not hit:
            break
        i, n = hit
        toks = toks[:i] + toks[i + n:]
    out = re.sub(r'\s+([,;])', r'\1', ' '.join(toks)).strip(' ,;')
    return out if [w for w in _words(out) if w and w not in FILLER] else ''


def _stem(word):
    w = word.lower()
    return w[:-2] if w.endswith('ches') else w.rstrip('s')


def _plural(phrase):
    """A rough number for the head of a noun phrase ("the flagstones between ...", "the floor and the stair")."""
    head = re.split(r'\s+(?:between|of|in|on|under|by|around|before|from|to|along|across|inside|beside)\s+', phrase)[0]
    last = head.split()[-1].lower()
    return ' and ' in head or (last.endswith('s') and not last.endswith(('ss', 'us', 'is', 'ics')))


def key_of(spec):
    """night, dim or day: the spec's "key", or read from the hour (an interior by day is dim)."""
    k = spec.get('key')
    if k:
        if k not in SHARE:
            raise SpecError('key must be night, dim or day')
        return k
    h = str(spec['hour']).lower()
    keys = ['night' if NIGHT.search(h) else 'dim' if DIM.search(h) else None, _clock_key(h)]
    keys = [k for k in keys if k]
    if keys:
        k = max(keys, key=DARK.index)
    elif DAYW.search(h):
        k = 'day'
    else:
        return 'dim'
    return 'dim' if k == 'day' and spec['kind'] not in ('street', 'exterior', 'nature', 'other_world') else k


def _clock_key(h):
    """night, dim or day from a clock hour in the hour slot, or None: before 5 and from 21 night, 5-7 and 18-21 dim (an
    hour "in the evening" is at least dim)."""
    m = CLOCK.search(h)
    if m:
        n = NUMBERS.get(m.group(1)) or int(m.group(1))
        when = m.group(2).replace('.', '').replace(' ', '')
        if when in ('am', 'inthemorning'):
            hr = n % 12
        elif when == 'atnight':
            hr = n + 12 if 6 <= n <= 11 else n % 12
        else:
            hr = n % 12 + 12
    else:
        m = CLOCK24.search(h)
        if not m:
            return None
        hr, when = int(m.group(1)), ''
    if hr < 5 or hr >= 21:
        return 'night'
    if hr < 7 or hr >= 18 or when == 'intheevening':
        return 'dim'
    return 'day'


def register_of(spec, key):
    style = spec.get('style', 'natural')
    if STYLES[style]:
        return STYLES[style]
    if spec.get('register'):
        if spec['register'] not in REGISTERS:
            taste('register is one of: ' + ', '.join(REGISTERS) + ' (the card carries %r as written)' % spec['register'])
        return spec['register']
    kind = spec['kind']
    if key == 'day':
        return 'sun-struck naturalism'
    if key == 'night' and kind in ('street', 'vehicle', 'exterior'):
        return 'noir chiaroscuro'
    if kind == 'room':
        return 'intimate domestic realism'
    if kind in ('hall', 'nature', 'other_world'):
        return 'monumental atmospheric light'
    return 'restrained prestige drama'


def _types(spec):
    """A spec of the wrong shape gets one plain line, never a traceback."""
    if not isinstance(spec, dict):
        raise SpecError('a spec is a JSON object {"id": ..., "kind": ..., ...}, not %s' % type(spec).__name__)
    for k in TEXT_FIELDS:
        if spec.get(k) is not None and (isinstance(spec[k], bool) or not isinstance(spec[k], (str, int, float))):
            raise SpecError('%s: one phrase of text, not %s' % (k, type(spec[k]).__name__))
    if spec.get('id') is not None and not FILE_ID.fullmatch(str(spec['id'])):
        raise SpecError('id: letters, digits, "_", "-" and "." only, it names the card file (%r)' % spec['id'])
    for k in LIST_FIELDS:
        v = spec.get(k)
        if v is not None and not (isinstance(v, list) and all(isinstance(i, str) for i in v)):
            what = ('one string' if isinstance(v, str) else 'a list with something other than text' if isinstance(v, list)
                    else type(v).__name__)
            raise SpecError('%s: a list of phrases (["%s"]), not %s' % (k, v if isinstance(v, str) else '...', what))
    if 'traces' in spec:
        traces = spec['traces']
        if not isinstance(traces, list) or len(traces) > 3 or any(not _t(t) for t in traces):
            raise SpecError('traces: up to three visible surface details as nonempty phrases')
    for k, fields in (('light', LIGHT_REQUIRED), ('view', ())):
        v = spec.get(k)
        if v is None:
            continue
        if not isinstance(v, dict):
            raise SpecError('%s: an object {%s}, not %s' % (k, ', '.join('"%s": ...' % f for f in fields) or '...',
                                                            type(v).__name__))
        bad = [f for f, x in v.items() if isinstance(x, bool) or not isinstance(x, (str, int, float))]
        if bad:
            raise SpecError('%s.%s: one phrase of text' % (k, bad[0]))
    mm = (spec.get('view') or {}).get('mm')
    if mm is not None and not (isinstance(mm, int) or (isinstance(mm, float) and mm.is_integer()) or
                               (isinstance(mm, str) and mm.strip().isdigit())):
        raise SpecError('view.mm: a number such as 24, not %r' % mm)


_ADVICE = []     # 1.2.5: the rules of taste the spec leaves aside, per card (main resets it)
_MODE = [None]   # the card's mode, set by main


def taste(msg):
    """a rule of taste: a SpecError as shipped; under `rewrite: "advise"` advice, and the card is built as the spec says."""
    if _MODE[0] == 'advise':
        _ADVICE.append(msg)
    else:
        raise SpecError(msg)


def check(spec):
    _types(spec)
    medium = str(spec.get('medium', 'photo')).strip().lower()
    if medium not in ('photo', 'photograph', 'film', 'live', 'live-action', 'live action'):
        raise SpecError('medium %r: this builder writes photographic cards (35mm film, a still photograph of a real place); '
                        'the card of a drawn or painted project is written by hand in the project\'s style anchor '
                        '(SKILL.md, Inside CineDance), and its plan is still written here' % spec.get('medium'))
    miss = [k for k in REQUIRED if not spec.get(k)]
    if miss:
        raise SpecError('missing: ' + ', '.join(miss))
    if spec['kind'] not in KINDS:
        raise SpecError('kind must be one of: ' + ', '.join(KINDS))
    lmiss = [k for k in LIGHT_REQUIRED if not spec['light'].get(k)]
    if lmiss:
        raise SpecError('light is missing: ' + ', '.join(lmiss))
    if spec.get('style', 'natural') not in STYLES:
        raise SpecError('style must be one of: ' + ', '.join(STYLES) + '; another photographic look goes in `register`, '
                        'a drawn or painted look is a card written by hand (SKILL.md, Inside CineDance)')
    if not isinstance(spec['palette'], list) or not spec['palette']:
        raise SpecError('palette: a list of three to five colours')
    if not 3 <= len(spec['palette']) <= 5:
        taste('palette: a list of three to five colours (%d given)' % len(spec['palette']))
    if not isinstance(spec['landmarks'], list) or not spec['landmarks']:
        raise SpecError('landmarks: a list with at least one way in or out')
    if 'behind the camera' in spec['light']['from'].lower():
        if spec.get('finish') == 'legacy':
            taste('light.from: the sun or source sits to the side or against the camera, never behind it')
    if len(_t(spec['mood']).split()) > 6:
        taste('mood: three words')
    kind, v = spec['kind'], spec.get('view', {})
    need = {'room': (), 'hall': ('camera',), 'vehicle': ('camera', 'door', 'across', 'toward'),
            'passage': ('camera', 'line', 'to', 'side'),
            'street': ('camera', 'line', 'to', 'side'), 'nature': ('camera', 'line', 'to', 'side'),
            'other_world': ('camera', 'line', 'to', 'side'),
            'exterior': ('camera', 'anchor', 'run_left', 'run_right')}[kind]
    form = v.get('form')
    if form and kind in INTERIOR:
        raise SpecError('view.form is for an exterior, a street, nature or another world; a narrow interior along a line '
                        '(corridor, keel catwalk, carriage aisle, ship passage) is kind passage')
    if form == 'corner':
        need = ('camera', 'anchor', 'run_left', 'run_right')
    elif form == 'line':
        need = ('camera', 'line', 'to', 'side')
    elif form:
        raise SpecError('view.form must be corner or line')
    vmiss = [k for k in need if not v.get(k)]
    if vmiss:
        raise SpecError('view is missing: ' + ', '.join(vmiss))
    for k, ok in (('long_side', ('left', 'right')), ('third', ('left', 'right')), ('enter', ('left', 'right'))):
        if v.get(k) is not None and v[k] not in ok:
            raise SpecError('view.%s must be left or right' % k)
    if v.get('long_side') and kind not in ('room', 'hall'):
        raise SpecError('view.long_side mirrors a room or a hall (the long wall on the left or the right)')
    c = spec.get('closed')
    if c is not None and not isinstance(c, (bool, str)):
        raise SpecError('closed: true, false or the openings the outside shows through ("the small round window")')
    if kind == 'other_world' and not spec.get('what'):
        raise SpecError('another world needs "what": what the place is, in one phrase')
    others = LIGHT_WORDS.findall(str(spec['light'].get('covers', '')) + ' ' + str(spec['light'].get('bounce', '')))
    stems = set(_stem(o) for o in others)
    for part, housings in HOUSED.items():
        if part in stems and stems & set(housings):
            stems.discard(part)
    if len(stems) > 1 and spec.get('finish') == 'legacy':
        taste('light: one source; the cover and bounce name several (%s)' % ', '.join(sorted(set(others))))


def era_of(spec):
    """(an adjective in front of the place, a clause after it): a decade or a century reads "a real 1930s ..."; any other
    era is its own short clause ("today", "in the late Victorian era"); an era the place already names is left out."""
    era = _t(spec.get('era', ''))
    place = _t(spec['place']).lower()
    if not era or era.lower() in place:
        return '', ''
    m = DECADE.match(era)
    if m:
        adj = (m.group(1) or '').replace(' ', '-') + m.group(2).replace(' ', '-')
        return ('', '') if m.group(2).lower() in place else (adj + ' ', '')
    return '', (era if re.match(r'(today|now|in|from|of|during|around|circa|at)\b', era) else 'in ' + era)


def opening(spec, key):
    kind = spec['kind']
    adj, era = era_of(spec)
    region = _t(spec.get('region', ''))
    hour, weather = _t(spec['hour']), _t(spec['weather'])
    # the card writes its own article: a place that starts with one reads "a real the ..." otherwise; a name keeps its own
    # ("The Hague tram depot", "A Coruña harbour front")
    place = adj + re.sub(r'^(?:[Tt]he|[Aa]n?)\s+(?![A-Z])', '', _t(spec['place']))
    if kind == 'other_world':
        built = '' if spec.get('built') else ' untouched'
        return ('Create a 16:9 still photograph: one wide establishing three-quarter view of a real,%s %s on another planet, '
                'photographed on location for a feature film: %s, %s, %s. %s'
                % (built, place, _t(spec['what']), hour, weather, OTHER_REAL))
    where = (' in ' + region) if region and kind != 'vehicle' else ''
    era = (', ' + era) if era else ''           # a clause of its own, set off by commas
    if kind == 'room':
        return ('Create a 16:9 still photograph of a real %s%s%s, %s, %s, taken from one corner of the room diagonally '
                'across into the opposite corner: one wide establishing three-quarter view in two-point perspective.'
                % (place, where, era, hour, weather))
    if kind == 'passage':
        return ('Create a 16:9 still photograph: one wide establishing three-quarter view down the length of a real %s%s%s, '
                '%s, %s.' % (place, where, era, hour, weather))
    if kind == 'vehicle':
        v = spec['view']
        parked = (', ' + region) if region else ''
        door = ('its wide-open ' if DOORLIKE.search(_t(v['door'])) else 'the open ') + _t(v['door'])
        return ('Create a 16:9 still photograph: one wide establishing three-quarter view of the inside of a real %s%s%s, '
                '%s, %s, seen from %s through %s, diagonally across %s toward %s.'
                % (place, era, parked, hour, weather, re.sub(r'^(?:on|in|at|by|beside|under|from)\s+', '', _t(v['camera'])),
                   door, _t(v['across']), _t(v['toward'])))
    tail = ', looking diagonally across the hall into its far corner' if kind == 'hall' else ''
    return ('Create a 16:9 still photograph: one wide establishing three-quarter view of a real %s%s%s, %s, %s%s.'
            % (place, where, era, hour, weather, tail))


def lens(spec):
    """The width of the view in plain words, from the spec's mm: the degrees the frame takes in from side to side."""
    kind = spec['kind']
    mm = int(spec.get('view', {}).get('mm', KIND[kind][0]))
    return WIDE.format(fov=FOV.get(mm, round(2 * 57.2958 * __import__('math').atan(18.0 / mm))))


def focus(spec):
    kind, v = spec['kind'], spec.get('view', {})
    near = _t(v.get('near', KIND[kind][3]))
    far = _t(v.get('far', KIND[kind][4]))
    haze = _t(v.get('haze', KIND[kind][5]))
    form = FOCUS_GROUND if kind in ('nature', 'other_world') else FOCUS
    target = _t(spec.get('focus') or spec['landmarks'][0])
    if kind == 'vehicle':
        # the view stands in the open door and the near door frame is soft: focus sits on what the view looks toward
        door = _t(v['door']).lower()
        if not spec.get('focus') or door in target.lower():
            target = _t(v['toward'])
    if spec.get('finish') != 'legacy':
        return f'Focus sits on {target}. The foreground and the far plane remain spatially legible.'
    return form.format(focus=target, near=near, far=far, haze=haze)


def _sv(subj, verb):
    """A slot as the subject of a verb: a slot with a comma closes its own clause ("the mast, 40 metres tall, sits on");
    a slot that already runs away keeps only the direction ("its front wall, which runs away along the lane, to the
    left"), never "runs away ... runs away"."""
    s = _t(subj)
    m = re.match(r'(runs? away|run away)\b\s*(.*)$', verb)
    if m and re.search(r'\b(?:runs?|running|ran) away\b', s):
        return '%s, %s' % (s, m.group(2)) if m.group(2) else s
    return '%s%s %s' % (s, ',' if ',' in s else '', verb)


def _sides(v, default_third='left'):
    """(third, enter): the far end's third and the side the near things come in from."""
    if v.get('third') in ('left', 'right'):
        third = v['third']
    elif v.get('enter') in ('left', 'right'):
        third = 'left' if v['enter'] == 'right' else 'right'
    else:
        third = default_third
    return third, ('right' if third == 'left' else 'left')


def view(spec):
    """The view paragraph: the form the kind takes, where the view stands, how wide it is, the focus."""
    kind, v = spec['kind'], spec.get('view', {})
    h = _t(v.get('height', KIND[kind][1]))
    deg = _t(v.get('degrees', KIND[kind][2] or ''))
    ground = _t(spec.get('ground', GROUND[kind]))
    form = v.get('form') or {'exterior': 'corner', 'street': 'line', 'nature': 'line', 'other_world': 'line'}.get(kind, kind)
    if form in ('room', 'hall'):
        short = _t(v.get('short_wall', 'end wall'))
        long_ = _t(v.get('long_wall', 'side wall'))
        corner = 'The far corner' if kind == 'room' else 'The far corner of the hall'
        stand = ('The view stands in the near corner, %s metres above the floor, about %s degrees off both walls.'
                 % (h, deg)) if kind == 'room' else \
                ('The view stands %s, %s metres above the %s, about %s degrees off both walls.'
                 % (_t(v['camera']), h, ground, deg))
        # the long wall on the right (the default) or, mirrored, on the left: `left` and `right` keep their frame sides
        long_side = v.get('long_side', 'right')
        short_side = 'left' if long_side == 'right' else 'right'
        far_things, near_thing = (spec['left'], spec['right']) if long_side == 'right' else (spec['right'], spec['left'])
        return ('%s, a vertical line where two walls meet, stands on the %s third of the picture. %s of it, the short %s '
                'runs away steeply to the %s edge: %s. %s of it, the long %s runs from the corner toward the viewpoint '
                'and out past the %s edge, its things growing larger as they come nearer: %s, then %s, largest, at the '
                '%s edge. The %s runs diagonally across the frame. %s %s'
                % (corner, short_side, _cap(short_side), short, short_side, _t(far_things), _cap(long_side), long_,
                   long_side, _t(spec['centre']), _t(near_thing), long_side, ground, stand, lens(spec)))
    if form == 'passage':
        # one-point down the length: the far end small and off centre, the near side large at the edge, both sides
        # running to it; no off-axis angle
        third, enter = _sides(v)
        line = _t(v['line'])
        over = _t(v.get('over', 'the ceiling'))
        other = _t(v.get('other', 'the opposite side'))
        return ('The view stands %s, %s metres above the %s, close to the %s-hand side, and looks straight down the length '
                'of %s. One-point perspective: the %s, %s and both sides run to one vanishing point at the far end, at %s, '
                'which stands small on the %s third of the picture. %s of it, %s from the far end toward the viewpoint and '
                'out past the %s edge, growing larger as it comes nearer. %s of it, %s steeply to the %s edge. The near end '
                'is wide and fills the bottom of the frame from edge to edge; the far end is small. %s %s'
                % (_t(v['camera']), h, ground, enter, line, ground, over, _t(v['to']), third, _cap(enter),
                   _sv(v['side'], 'runs'), enter, _cap(third), _sv(other, 'runs away'), third, lens(spec), focus(spec)))
    if form == 'vehicle':
        short = _t(spec.get('short', 'vehicle'))
        return ('The view stands %s just outside the open %s, %s metres above the %s, and looks into the %s diagonally '
                'forward across the cabin, about %s degrees off its long axis. Two-point perspective: %s from the '
                'open doorway away to the far side on the left third, foreshortened; %s in the centre, seen at an '
                'angle from behind and the side; the door frame comes toward the viewpoint at the right edge. %s %s'
                % (_t(v['camera']), _t(v['door']), h, ground, short, deg,
                   _sv(v['across'], 'run' if _plural(_t(v['across'])) else 'runs'),
                   _sv(v['toward'], 'sit' if _plural(_t(v['toward'])) else 'sits'), lens(spec), focus(spec)))
    if form == 'corner':
        third = v.get('third', 'right')
        other = 'left' if third == 'right' else 'right'
        return ('The view stands %s, %s metres above the %s, about %s degrees off %s. Two-point perspective: %s the %s '
                'third; %s, foreshortened; %s. %s %s'
                % (_t(v['camera']), h, ground, deg, _t(v.get('off', v['run_left'])), _sv(v['anchor'], 'sits on'), third,
                   _sv(v['run_left'], 'runs away to the %s' % other), _sv(v['run_right'], 'runs away to the %s' % third),
                   lens(spec), focus(spec)))
    third, enter = _sides(v)
    if kind == 'street':
        line = _t(v['line'])
        return ('The view stands %s, %s metres above the %s, about %s degrees off the line of %s. Two-point perspective: '
                'the far end of %s, at %s, stands on the %s third of the picture. %s of it, %s from the far end toward '
                'the viewpoint and out past the %s edge, growing larger as it comes nearer. %s of it, the opposite side runs '
                'away steeply to the %s edge. %s diagonally across the frame from the bottom edge to the %s third. %s %s'
                % (_t(v['camera']), h, ground, deg, line, line, _t(v['to']), third, _cap(enter), _sv(v['side'], 'runs'),
                   enter, _cap(third), third, _cap(_sv(line, 'runs')), third, lens(spec), focus(spec)))
    return ('The view stands %s, %s metres above the %s, about %s degrees off the line of %s. Two-point perspective: %s '
            'at the bottom %s corner and runs away diagonally to %s on the %s third, foreshortened; %s. %s %s'
            % (_t(v['camera']), h, ground, deg, _t(v['line']), _sv(v['line'], 'enters'), enter, _t(v['to']), third,
               _sv(v['side'], 'runs away to the %s' % enter), lens(spec), focus(spec)))


def shopfronts(spec):
    """The shopfront sentence and the street-name plates belong to the view kind: a street always, an exterior that names
    a shop; never a room, a hall, a passage or a vehicle ("a drinks bar" in a lounge is a counter)."""
    kind = spec['kind']
    if kind == 'street':
        return True
    if kind != 'exterior':
        return False
    text = ' '.join([spec['left'], spec['centre'], spec['right']] + list(spec['landmarks'])).lower()
    return bool(SHOP_WORDS.search(text))


def short_name(spec):
    """the place's head noun for "The {short} stands empty": the last word before the first preposition, participle or
    clause word of the place's first phrase ("tearoom" in "small old-city tearoom up one flight of stairs"); a plural
    head reads as "place" so the verb agrees."""
    if spec.get('short'):
        return _t(spec['short'])
    stop = {'of', 'in', 'on', 'at', 'by', 'under', 'with', 'beside', 'near', 'behind', 'above', 'below', 'between',
            'along', 'through', 'over', 'across', 'around', 'among', 'inside', 'for', 'from', 'to', 'carved', 'cut',
            'lined', 'after', 'before', 'during', 'following', 'since', 'until', 'up', 'down', 'where', 'that', 'which',
            'used', 'built', 'facing', 'overlooking', 'looking', 'leading', 'running', 'opening', 'filled', 'covered'}
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", _t(spec['place']).split(',')[0])
    head = words[-1] if words else 'place'
    for i, w in enumerate(words):
        if i and w.lower() in stop:
            head = words[i - 1]
            break
    if head.lower().endswith('s') and not head.lower().endswith(('ss', 'us', 'is')):
        return 'place'
    return head


def closed(spec):
    """The closed-all-round sentence for the inside of a hull or an enclosed vehicle, or ''. `closed`: true, false, or the
    openings the outside shows through; on by default for a passage inside a hull, ship, aircraft or train (a keel came
    back open underneath). With no openings given, the windows, portholes or hatches the map names are the openings."""
    c = spec.get('closed')
    if c is False or spec['kind'] not in INTERIOR:
        return ''
    if c is None and not (spec['kind'] == 'passage' and HULL.search(_t(spec['place']).lower())):
        return ''
    if isinstance(c, str) and _t(c):
        openings = _t(c)
    else:
        text = ' '.join([spec['left'], spec['centre'], spec['right']] + list(spec['landmarks'])).lower()
        found = list(dict.fromkeys(OPENING_PLURAL.get(m, m) for m in OPENINGS.findall(text)))
        openings = ('its ' + _join(found)) if found else ''
    return CLOSED.format(short=short_name(spec), only=CLOSED_ONLY.format(openings=openings) if openings else '')


def geography(spec):
    kind = spec['kind']
    out = []
    if kind not in ('room', 'hall'):
        out.append('On frame left, %s. In the centre, %s. On frame right, %s.' % (_t(spec['left']), _t(spec['centre']),
                                                                                  _t(spec['right'])))
    elif spec.get('floor'):
        out.append(_cap(_t(spec['floor'])) + '.')
    if shopfronts(spec) and spec.get('finish') == 'legacy':
        out.append(SIGNS)
    if closed(spec):
        out.append(closed(spec))
    # Scenecraft: retain only frame-readable marks of use, without changing the plan.
    for trace in spec.get('traces', []):
        out.append(_cap(_t(trace)) + '.')
    out.append('In plain view: %s.' % _join(spec['landmarks']))
    ground = _t(spec.get('ground', GROUND[kind]))
    clear = _t(spec.get('clear') or ('the %s down the middle of %s' % (ground, _t(spec['view']['line'])) if kind == 'passage'
                                     else 'the %s between the viewpoint and the centre of the frame' % ground))
    size = _t(spec.get('clear_m', 'three' if kind in ('room', 'vehicle') else 'one' if kind == 'passage' else 'ten'))
    if kind == 'vehicle':
        out.append('%s %s clear and in view, the cabin about %s metres across.'
                   % (_cap(clear), 'stay' if _plural(clear) else 'stays', size))
    else:
        out.append('%s %s clear, about %s metres across.' % (_cap(clear), 'stay' if _plural(clear) else 'stays', size))
    if kind in ('room', 'hall'):
        out.append(focus(spec))
    return ' '.join(out)


def light(spec, key):
    L = spec['light']
    name = _t(L['name'])
    src = _t(L.get('source', name))
    quality = _t(L.get('quality', 'hard'))
    frm = dedup(_t(L['from']), src)
    parts = ['One source lights the place: %s, %s%s.' % (src, (frm + ', ') if frm else '',
                                                          CLIP.format(quality=quality, colour=_t(L['colour'])))]
    parts.append('%s; %s.' % (_cap(_t(L['covers'])), _t(L.get('falloff', FALLOFF))))
    if L.get('bounce'):
        parts.append(_cap(_t(L['bounce'])) + '.')
    parts.append(_cap(_t(spec['air'])) + '.')
    parts.append('%s %s: %s, %s' % (HOLD[key], _t(L['dark']), SHARE[key], DEEP))
    return ' '.join(parts)


def colour(spec, key):
    L = spec['light']
    name = _t(L['name'])
    style = spec.get('style', 'natural')
    pal = (DESIGNED if STYLES[style] else MUTED).format(colours=', '.join(_t(c) for c in spec['palette']))
    return ' '.join([LOCAL.format(colour=_t(L['colour']), name=name), pal, TONE[key] + MATTE, TEXTURE])


def film(spec, key):
    mood = _t(spec['mood'])
    return ' '.join([REGISTER.format(register=register_of(spec, key)), FILM.format(name=_t(spec['light']['name'])),
                     _cap(mood) + '.'])


def exclusions(spec):
    """The closing paragraph, in positive words: the place stands empty, every surface is blank, the view stays
    three-quarter, one source lights it."""
    kind = spec['kind']
    short = short_name(spec)
    more = [re.sub(r'^(?:a|an|the|any|some|its)\s+', '', _t(a), flags=re.I) for a in spec.get('also_empty', [])]
    more = [m for m in more if m]
    also = (' and its ' + _join(more)) if more else ''
    text = ' '.join([spec['left'], spec['centre'], spec['right']] + list(spec['landmarks'])).lower()
    seats = SEATS if kind == 'vehicle' else (SEATS_PASSAGE if kind == 'passage' and SEATED.search(text) else '')
    empty = EMPTY.format(short=short, also=also, seats=seats, glass=GLASS.get(kind, GLASS_BUILT))
    if kind in ('nature', 'other_world') and not spec.get('built'):
        blank = BLANK_LAND
    else:
        blank = BLANK.format(signs=BLANK_STREET if shopfronts(spec) else BLANK_SIGNS)
    if kind == 'passage':
        third, enter = _sides(spec.get('view', {}))
        square = SQUARE_PASSAGE.format(third=third, enter=enter)
    else:
        square = SQUARE_ROOM if kind in ('room', 'hall') else SQUARE
    if spec.get('finish') != 'legacy':
        return plate_art.close(empty, square)
    return ' '.join([empty, blank, square, LOOK.format(name=_t(spec['light']['name']))])


def warnings(spec):
    """Advice that never blocks a card: what the spec chooses that the model is known to bend."""
    out = []
    text = ' '.join(str(spec.get(k, '')) for k in ('place', 'what', 'left', 'centre', 'right', 'ground', 'weather')).lower()
    if spec.get('finish') != 'legacy':
        out.extend(plate_art.visible(spec)[1])
    hits = sorted(set(WHITE.findall(text)))
    if spec.get('finish') == 'legacy' and key_of(spec) == 'day' and hits:
        out.append(WHITE_DAY % ', '.join(hits))
    if spec['kind'] == 'vehicle' and _long_cabin(spec):
        out.append(LONG_CABIN_WARN)
    place = _t(spec['place']).lower()
    if spec['kind'] in ('street', 'room', 'hall') and PASSAGE_WORDS.search(place):
        out.append(PASSAGE_WARN % PASSAGE_WORDS.search(place).group(0))
    if spec.get('closed') is False and spec['kind'] in INTERIOR and HULL.search(place):
        out.append(CLOSED_WARN)
    return out


# ---- the edit: a second state of a card from the card itself, one change ----
EDIT_REQUIRED = ('id', 'base', 'change', 'what')
EDIT_FIELDS = EDIT_REQUIRED + ('light', 'short', 'crowd', 'new_light')
EDIT_KEEP = ('Keep everything exactly: the geometry, the viewpoint, the width of the view, {light}, the materials and every '
             'thing in its place.')
EDIT_EMPTY = 'The {short} stays empty.'


def is_edit(spec):
    return isinstance(spec, dict) and 'base' in spec and 'change' in spec


def build_edit(spec):
    """The edit prompt for a second state of a card (references/state_edits.txt): the kept part word for word, then the
    one change. `light` names the base card's source ("the instrument board"); an hour change keeps the direction of the
    light and may bring the new hour's source; `crowd: true` is the crowd version (adults at their own business)."""
    if not isinstance(spec, dict):
        raise SpecError('an edit spec is a JSON object {"id", "base", "change", "what"}')
    bad = [k for k in spec if k not in EDIT_FIELDS and not k.startswith('_')]
    if bad:
        raise SpecError('edit: unknown field(s) %s (%s)' % (', '.join(bad), ', '.join(EDIT_FIELDS)))
    miss = [k for k in EDIT_REQUIRED if not spec.get(k)]
    if miss:
        raise SpecError('edit is missing: ' + ', '.join(miss))
    for k in ('id', 'base', 'change', 'what', 'light', 'short'):
        if spec.get(k) is not None and not isinstance(spec[k], str):
            raise SpecError('%s: one phrase of text' % k)
    if not FILE_ID.fullmatch(spec['id']):
        raise SpecError('id: letters, digits, "_", "-" and "." only, it names the edit file (%r)' % spec['id'])
    change = _t(spec['change'])
    if card_lint.TWO_CHANGES.search(change):
        taste('change: one change per edit ("%s" names two); make the second edit on the first one\'s card' % change)
    hour = change.lower().startswith('the hour')
    if hour:
        keep = 'the direction of the light'
    elif spec.get('light'):
        keep = 'the light of ' + re.sub(r'^the light of\s+', '', _t(spec['light']), flags=re.I)
    else:
        keep = 'the light'
    what = _t(spec['what'])
    parts = [EDIT_KEEP.format(light=keep), 'Change only %s: %s.' % (change, what)]
    if not spec.get('crowd'):
        parts.append(EDIT_EMPTY.format(short=_t(spec.get('short') or 'place')))
    return ' '.join(parts) + '\n'


# ---- the plan of a passage for the video skill: set-ups from both ends and from a side, one side of the action line ----
def _metres(v, name, default=None):
    x = v.get(name, default)
    if x is None:
        raise SpecError('view.%s: the passage\'s %s in metres, for the plan' % (name, name[:-2]))
    if isinstance(x, bool) or not isinstance(x, (int, float, str)):
        raise SpecError('view.%s: a number of metres' % name)
    try:
        x = float(x)
    except ValueError:
        raise SpecError('view.%s: a number of metres, not %r' % (name, x))
    if x <= 0:
        raise SpecError('view.%s: more than 0 metres' % name)
    return x


def _r(x):
    return round(x, 2) + 0.0


def _facing(frm, to):
    return _r(math.degrees(math.atan2(to[0] - frm[0], to[1] - frm[1])))


def plan(spec):
    """A plan skeleton (references/plan.md) for a passage card: x to the right of the card's view, y away from it. The
    action runs along the passage; the card's set-up A at the near end, B at the far end looking back, C beside the
    passage halfway along looking across it; all three stand on the card camera's side of the action line, which
    `line_side` names for the video spec's blocking (set-ups on both sides flip the fight line)."""
    check(spec)
    if spec['kind'] != 'passage':
        raise SpecError('--plan writes the plan of a passage (kind passage); other places: references/plan.md')
    v = spec['view']
    length = _metres(v, 'length_m')
    width = _metres(v, 'width_m', 1.2)
    ceiling = _metres(v, 'ceiling_m', 2.2)
    third, enter = _sides(v)
    s = 1.0 if enter == 'right' else -1.0              # the card camera's side of the passage
    d = max(0.35, width / 2 - 0.25)                     # the card camera stands this far off the centre line
    side = _metres(v, 'side_m', width / 2 + 0.8)        # a side set-up: a doorway, a bay, a girder beside a catwalk
    ax = -s * d
    line = _t(v['line'])
    near_y = _r(max(1.5, 0.3 * length))
    far_y = _r(min(length - 1.0, near_y + 1.4))
    mid = (ax, (near_y + far_y) / 2)
    b_at = (ax + s * max(0.3, min(width / 2 - 0.15, 0.5)), max(far_y + 1.0, length - 0.6))
    c_at = (ax + s * side, mid[1])
    wx = ax + s * width / 2                             # the near side of the passage
    short = short_name(spec)
    place = {
        'card': '@' + spec['id'],
        'name': 'the ' + short,
        'hour': _t(spec['hour']),
        'exterior': False,
        'map': 'the %s seen down its length from %s: the far end, %s, small on the %s third; frame %s: %s; frame %s: %s'
               % (short, re.sub(r'^(?:on|in|at|by|beside|under|from)\s+', '', _t(v['camera'])), _t(v['to']), third, enter,
                  _t(v['side']), third, _t(v.get('other', 'the opposite side'))),
        'plan': {
            'card_cam': [0, 0],
            'card_facing': 0,
            'ceiling_m': _r(ceiling),
            'marks': {
                # the near side has a gap where set-up C looks in (a doorway, a bay, a gap between girders)
                'side_wall': {'line': [[_r(wx), 0.0], [_r(wx), _r(mid[1] - 0.6)]], 'en': _t(v['side'])},
                'side_wall_far': {'line': [[_r(wx), _r(mid[1] + 0.6)], [_r(wx), _r(length)]], 'en': _t(v['side'])},
                'side_opening': {'at': [_r(wx), _r(mid[1])], 'opening': True,
                                 'en': 'the opening in %s level with the spots' % _t(v['side'])},
                'other_wall': {'line': [[_r(ax - s * width / 2), 0.0], [_r(ax - s * width / 2), _r(length)]],
                               'en': _t(v.get('other', 'the opposite side of ' + line))},
                'far_end': {'at': [_r(ax), _r(length)], 'en': _t(v['to']), 'exit': True, 'opening': True},
                # what set-up C sees across the passage (a mark in view for its medium and full shots)
                'across': {'at': [_r(ax - s * width / 2), _r(mid[1])],
                           'en': _t(v.get('other', 'the opposite side of ' + line))},
            },
            'spots': {
                'near': {'at': [_r(ax), near_y], 'en': 'on %s, nearer the viewpoint' % line},
                'far': {'at': [_r(ax), far_y], 'en': 'on %s, %s metres farther along' % (line, _r(far_y - near_y))},
            },
        },
        'setups': {
            'A': {'en': 'the near end of %s, looking down its length' % line, 'at': [0, 0], 'facing': 0, 'card': True},
            'B': {'en': 'the far end of %s, looking back down its length' % line, 'at': [_r(b_at[0]), _r(b_at[1])],
                  'facing': _facing(b_at, mid)},
            'C': {'en': 'beside %s level with the spots, looking across it' % line, 'at': [_r(c_at[0]), _r(c_at[1])],
                  'facing': _facing(c_at, mid)},
        },
        'line_side': 'side_wall',
        'action_line': {'from': [_r(ax), 0.5], 'to': [_r(ax), _r(length)],
                        'en': 'the action runs along %s; set-ups A, B and C stand on its %s-hand side: give the video '
                              'spec "blocking": {"line_side": "side_wall"}' % (line, enter)},
    }
    return place


def build(spec):
    """The card prompt for one spec: seven paragraphs, the fixed sentences word for word; an edit spec gives the edit."""
    if is_edit(spec):
        if 'art' in spec or 'traces' in spec:
            raise SpecError('one edit only: describe the visible change in what, keep the approved master')
        return build_edit(spec)
    check(spec)
    key = key_of(spec)
    finish = spec.get('finish','scenecraft')
    if finish == 'legacy':
        if 'art' in spec:
            raise SpecError('legacy reproduces an old card only. Omit legacy to use art.')
        paras = [opening(spec, key), view(spec), geography(spec), light(spec, key), colour(spec, key),
                 film(spec, key), exclusions(spec)]
    elif finish == 'scenecraft':
        try:
            art = plate_art.prepare(spec, key)
        except ValueError as e:
            raise SpecError(str(e)) from e
        copy = dict(spec,traces=art['keep'])
        start = opening(copy, key).replace('Create a 16:9 still','Create a still')
        if copy['kind']=='other_world':
            start = start.replace(OTHER_REAL, 'It is a location photograph of a real place with tangible surface detail.')
        paras = [start, view(copy), geography(copy), plate_art.lighting(copy,key,art,_t,dedup),
                 plate_art.colour(copy,art,_t,LOCAL),
                 plate_art.finish(copy,key,art,_t,register_of(copy,key)), exclusions(copy)]
    else:
        raise SpecError('finish: scenecraft or legacy')
    return '\n\n'.join(paras) + '\n'


def main(argv):
    out = None
    quiet = '--quiet' in argv
    want_plan = '--plan' in argv
    argv = [a for a in argv if a not in ('--quiet', '--plan')]
    out_flag = '--out' in argv
    if out_flag:
        i = argv.index('--out')
        out = argv[i + 1] if i + 1 < len(argv) else None
        argv = argv[:i] + argv[i + 2:]
    if len(argv) != 1 or (out_flag and not out):
        print(__doc__)
        return 2
    try:
        with open(argv[0], encoding='utf-8') as f:
            data = json.load(f)
    except OSError as e:
        print('SPEC  %s  -> cannot read the file: %s' % (argv[0], e.strerror or e))
        return 2
    except ValueError as e:
        print('SPEC  %s  -> not valid JSON: %s' % (os.path.basename(argv[0]), str(e).splitlines()[0]))
        return 2
    specs = data if isinstance(data, list) else [data]
    bad = 0
    for spec in specs:
        sid = spec.get('id', '?') if isinstance(spec, dict) else '?'
        edit = is_edit(spec)
        del _ADVICE[:]
        _MODE[0] = card_lint.rewrite_mode(spec)
        try:
            text = build(spec)
            warns = [] if edit else warnings(spec)
            place = plan(spec) if want_plan and not edit and spec.get('kind') == 'passage' else None
        except SpecError as e:
            print('SPEC  %s  -> %s' % (sid, e))
            bad = max(bad, 2)
            continue
        except (TypeError, ValueError, KeyError, AttributeError, IndexError) as e:
            print('SPEC  %s  -> a field has the wrong type or value (%s: %s)' % (sid, type(e).__name__, e))
            bad = max(bad, 2)
            continue
        if edit:
            change = _t(spec['change']).lower()
            words, fails = card_lint.lint_edit(text, bool(spec.get('new_light')) or change.startswith('the hour'), warns)
        else:
            words, fails = card_lint.lint(text, 'seedream', warns)
        fails, advice = card_lint.split_taste(fails, _MODE[0])
        advice = list(_ADVICE) + advice
        if out:
            os.makedirs(out, exist_ok=True)
            with open(os.path.join(out, '%s.txt' % spec['id']), 'w', encoding='utf-8') as f:
                f.write(text)
            if place is not None:
                with open(os.path.join(out, '%s.plan.json' % spec['id']), 'w', encoding='utf-8') as f:
                    f.write(json.dumps(place, ensure_ascii=False, indent=1) + '\n')
        elif not quiet:
            sys.stdout.write(text)
            if place is not None:
                sys.stdout.write(json.dumps(place, ensure_ascii=False, indent=1) + '\n')
        print('%s  %s  %d words' % ('OK  ' if not fails else 'FAIL', spec['id'], words) +
              ('' if not fails else '  -> ' + '; '.join(fails)) + ''.join('\n      advice: ' + w for w in advice) +
              ''.join('\n      warn: ' + w for w in warns) +
              ('\n      plan: %s.plan.json' % spec['id'] if place is not None and out else ''))
        if fails:
            bad = max(bad, 1)
    return bad


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
