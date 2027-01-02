"""Cinematography for a readable master. Only consumes the map, never edits it."""
import re

REGISTERS = {
    'narrative': 'A lived-in view at human scale, foreground weight framing the point of attention',
    'editorial': 'A precise locked composition with controlled colour and clean separation of forms',
    'action': 'Strong lines carry the eye down the clear route, with space ahead of the action',
    'performance': 'An edge-of-stage perspective, physical light outlining the layers of the space',
    'empty': 'A still composition, with a long readable recession between planes',
}
OPTICS = {
    'spherical': 'Clean spherical optics, round distant highlights and a consistent scale across the frame',
    'anamorphic': 'Vintage anamorphic optics, a mild oval to distant highlights and slight edge falloff',
    'neutral': 'Natural perspective with clear contours across the usable depth',
}
NEAR = re.compile(r'\b(?:tiny|minute|hairline|microscopic|millimet\w*|submillimet\w*|stitch\w*|engraved|pinhead|thread count|fine scratches)\b|细小|毫米|刻字',re.I)
LOW = re.compile(r'\b(?:far|distant|in darkness|darkest|unlit|motion blur|at speed|shadowed distance|out of focus|deep background)\b|远端|远处|暗处|失焦',re.I)
CONFLICT = re.compile(r'\b(?:every (?:texture|surface) stays soft and matte|gentle micro-contrast|barely visible texture|clips? to (?:pure )?white|every edge stays soft|only a trace of detail)\b',re.I)


def line(s, key):
    if not isinstance(s,str) or not s.strip(' .') or any(c in s for c in '\n\r[]'):
        raise ValueError(f'{key} needs a visible, single-line description')
    return s.strip().rstrip('.')


def sentence(s):
    return s[0].upper()+s[1:].rstrip('.')+'.'


def visible(spec):
    """Reject unseen information, retaining an explicit silhouette fallback when supplied."""
    keep, notes = [], []
    for i, trace in enumerate(spec.get('traces', [])):
        if NEAR.search(trace) and LOW.search(trace):
            notes.append(f'traces[{i}] omitted: small detail outside the usable light, focus or distance')
        else:
            keep.append(trace)
    art = spec.get('art', {})
    if not isinstance(art,dict):
        raise ValueError('art must be an object')
    entries = art.get('details', [])
    if not isinstance(entries,list):
        raise ValueError('art.details must be a list')
    for i, d in enumerate(entries):
        if not isinstance(d,dict):
            raise ValueError('art.details entries require text, distance, motion and light decisions')
        text = line(d.get('text'),'detail.text')
        reasons = []
        for k in ('distance_ok','motion_ok','light_ok'):
            if type(d.get(k)) is not bool:
                raise ValueError(f'art.details[{i}].{k} must be true or false')
            if not d[k]:
                reasons.append(k[:-3])
        if NEAR.search(text) and LOW.search(text):
            reasons.append('scale')
        if not reasons:
            keep.append(text)
        else:
            notes.append('detail %d omitted (%s)' % (i, ', '.join(reasons)))
            if 'fallback' in d:
                replacement=line(d['fallback'],'fallback')
                if NEAR.search(replacement) or replacement.casefold()==text.casefold():
                    raise ValueError('fallback must reduce the detail to a readable shape or colour')
                keep.append(replacement)
    return list(dict.fromkeys(keep)), notes


def prepare(spec, key):
    """Optional richer brief for a new scene. Existing 1.6 geometry is valid without it."""
    art=spec.get('art',{})
    keep, notes=visible(spec)
    unknown=set(art)-{'register','lens','planes','materials','accents','details','night','grain','intent'}
    if unknown:
        raise ValueError('unknown art field: '+', '.join(sorted(unknown)))
    kind=spec['kind']
    default='empty' if kind in ('nature','other_world','exterior') else 'narrative'
    register=art.get('register', default)
    lens=art.get('lens','spherical' if register=='editorial' else 'anamorphic')
    grain=art.get('grain','fine')
    if register not in REGISTERS or lens not in OPTICS or grain not in ('fine','strong','clean'):
        raise ValueError('unknown art.register, art.lens or art.grain, see spec.md')
    night=art.get('night','open' if kind in ('nature','other_world','exterior') else 'practical')
    if night not in ('open','practical') or ('night' in art and key!='night'):
        raise ValueError('art.night applies only at night and must be open or practical')
    v=spec.get('view',{})
    focus = spec.get('focus') or spec['landmarks'][0]
    if kind=='vehicle':
        focus = v.get('toward',focus)
    planes = art.get('planes', [v.get('near','the near ground'),focus,v.get('far','the far boundary')])
    if not isinstance(planes,list) or len(planes)!=3:
        raise ValueError('art.planes must name three physical surfaces from near to far')
    near, mid, far = [line(x,'planes') for x in planes]
    if len({x.casefold() for x in (near, mid, far)})!=3:
        raise ValueError('art.planes needs distinct near, middle and far subjects')
    materials = art.get('materials',[])
    if not isinstance(materials,list):
        raise ValueError('art.materials must be a list of surface and response pairs')
    surfaces=[]
    for m in materials:
        if not isinstance(m,dict):
            raise ValueError('material needs surface and response')
        surfaces.append(sentence(line(m.get('surface'),'surface')+' '+line(m.get('response'),'response')))
    accents=art.get('accents',[])
    if not isinstance(accents,list):
        raise ValueError('art.accents must list colour and source pairs')
    for a in accents:
        if not isinstance(a,dict):
            raise ValueError('accent needs colour and source')
        surfaces.append(sentence(line(a.get('colour'),'colour')+' belongs to '+line(a.get('source'),'source')))
    intent = sentence(line(art['intent'],'intent')) if 'intent' in art else ''
    if CONFLICT.search(' '.join(surfaces+[intent])):
        raise ValueError('replace global softness or clipping with a local material response')
    return dict(keep=keep, notes=notes, register=register, lens=lens, grain=grain, night=night,
                planes=(near,mid,far), materials=' '.join(surfaces), intent=intent)


def lighting(spec, key, a, clean, dedup):
    light=spec['light']
    source=clean(light.get('source',light['name']))
    origin=dedup(clean(light['from']),source)
    quality=clean(light.get('quality','directional'))
    first='One main source lights the place: '+source+(', '+origin if origin else '')
    lines=[first+', casting '+quality+' '+clean(light['colour'])+' light.',
           sentence(clean(light['covers'])),sentence(clean(light.get('falloff','The light weakens beyond those surfaces')))]
    if light.get('bounce'):
        lines.append(sentence(clean(light['bounce'])))
    lines.append('Shadow holds '+clean(light['dark'])+'.')
    if key=='night':
        if a['night']=='open':
            lines.append('At night only the visible source and its immediate spill describe the ground. Beyond its reach, dark silhouettes break the sky, with a faint separation at the horizon.')
        else:
            lines.append('At night the practical light makes local pools of exposure. Lit edges and reflections mark their reach, with dark intervals between them.')
    elif key=='dim':
        lines.append('Hold the available light in the midtones and preserve colour in the dimmer planes.')
    else:
        lines.append('Daylight separates open shade from direct light with a soft shoulder at the bright end.')
    near,mid,far=a['planes']
    lines.extend([sentence(clean(spec['air'])),
                  f'A thin layer of air begins at {near}, crosses {mid} and gradually lowers contrast toward {far}, shifting distant values toward the ambient colour.'])
    return ' '.join(lines)


def colour(spec, a, clean, local):
    light=spec['light']
    palette=', '.join(clean(x) for x in spec['palette'])
    return ' '.join(x for x in [
        local.format(colour=clean(light['colour']), name=clean(light['name'])),
        'The palette follows the surfaces: '+palette+'.', a['materials'],
        'Low overall contrast, gently lifted blacks with separated shadow detail and highlights rolling off softly.',
        'High local contrast on resolved materials preserves the different responses of rough, reflective and translucent surfaces in focus.'
    ] if x)


def finish(spec, key, a, clean, register):
    texture={'clean':'A clean image with smooth colour transitions',
             'fine':'Fine organic film grain increases in the shadows',
             'strong':'Pronounced film grain is densest in lifted shadows'}[a['grain']]
    stock='Colour negative film, tungsten-balanced for practicals' if key=='night' and a['night']=='practical' else 'Colour negative film with restrained colour separation'
    return ' '.join(x for x in [
        REGISTERS[a['register']]+'.', a['intent'], OPTICS[a['lens']]+'.',
        'Keep the geometry and the routes legible.', stock+'.', texture+'.',
        'Small bright sources bloom locally while their colour stays distinct.',
        sentence(register),sentence(clean(spec['mood']))] if x)


def close(empty, square):
    return ' '.join([empty, square, 'The exits and their clear approaches remain readable.',
                     'All lettering fields stay blank. Preserve the specified surface condition.'])


def lint(body, last):
    fails=[]
    if CONFLICT.search(body+' '+last):
        fails.append('conflicting global matte, clipped highlights or crushed shadow instruction')
    for k, pattern in [
        ('exposure',r'highlights? rolling off softly|soft highlight roll.?off'),
        ('black floor',r'(?:lifted blacks|blacks lifted)'),
        ('material response',r'high (?:local |micro[ -]?)contrast'),
        ('tonal range',r'low (?:overall|macro) contrast'),
        ('depth',r'gradually lowers contrast toward'),
        ('optics',r'anamorphic|spherical|natural perspective'),
        ('access',r'clear approaches remain readable')]:
        if not re.search(pattern,body+' '+last,re.I):
            fails.append('missing Scenecraft '+k)
    if 'anamorphic' in body and ('spherical optics' in body or 'small and round' in last):
        fails.append('conflicting lens treatments')
    return fails
