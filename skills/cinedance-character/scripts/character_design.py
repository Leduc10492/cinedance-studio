"""Visual identity checks for Joey-style character assets. No network or image analysis."""
import re


def phrase(obj, key):
    value = obj.get(key)
    if (not isinstance(value, str) or any(c in value for c in '[]\n\r')
            or value.strip().casefold().strip('.。') in ('', 'tbd', 'none', 'n/a', 'unknown', '待定')):
        raise ValueError(f'design.{key}: supply an actual observation, not a placeholder')
    return value.strip().rstrip('.。')


def match(text, pattern):
    return bool(re.search(pattern, text, re.I))


# A broad cue can be anatomical, graphic or an existing silhouette. No invented scars.
SHAPE = r'\b(?:brows?|eyebrows?|eyelids?|lids?|eyes?|lashes|canth\w+|iris\w*|irises|nose|nostrils?|bridge|lips?|mouth|jaw\w*|chin|cheek\w*|ear\w*|temple\w*|hairline|fringe|bangs|forehead|profile|curls?|bob|beak|muzzle|silhouette|horns?|crest|parting|widow.s peak|freckles)\b|眉|眼|睑|鼻|唇|嘴|颧|颌|下巴|耳|发际|刘海|侧影|轮廓'
LANDMARK = r'\b(?:left|right|under|below|above|across|at|beside|outer|inner|between|near|against|over|along|toward|tip|corner|centre|center|middle|just|ends?|reaches|sits|to|base|on|bent|hooked|crooked|arched|asymmetric\w*|off-cent\w+)\b|左|右|上方|下方|内侧|外侧|末端|靠近|齐|偏|之间'
REL = r'\b(?:than|relative to|compared (?:to|with)|in relation to|as \w+ as|wider|broader|narrower|longer|shorter|twice|half|equal|match\w*|same width|over a|above|below|reaches|level with|in line with|outspan\w*|extends? past|aligned with)\b|比|略宽于|窄于|长于|短于|齐平|等宽|相对|延伸到'
BODY = r'\b(?:shoulders?|hips?|pelvis|torso|waist\w*|frame|build|chest|legs?|arms?|forearms?|elbows?|knees?|neck|spine|limbs?|head|trunk|ribcage|hands?|back|wings?|tail|feet|wrists?|body|thighs?|silhouette|heel\w*|ankle\w*|fingers?)\b|肩|胯|腰|手|上身|下身|腿|臂|躯干|颈|膝|头|背'
GENERIC = r'\b(?:pretty|nice|attractive|perfect|beautiful|handsome|good.looking|normal|generic|ordinary|stunning|pretty slim|young|slim|average|plain|eyes?|nose|lips?|hair|brows?|person|man|woman|face|a|an|and|girl|guy|with)\b|漂亮|好看|纤瘦|年轻|普通|完美|女孩|女生|女性|男人|女人|帅气|五官|脸蛋|身材|清秀|美女|眼睛|鼻子|的|和'


def specific(value):
    return bool(re.sub(r'[\W_]+', '', re.sub(GENERIC, '', value, flags=re.I)))


def relative(value):
    return match(value, REL) and len(set(re.findall(BODY, value.lower()))) >= 2


def anchor(value):
    return match(value, SHAPE) and match(value, LANDMARK) and specific(value)


def sentence(s):
    return s.rstrip(' .。') + '.'


def check(s):
    """Explicit brief for new designs. Allow grounded 1.6 reference sheets to be reused."""
    mode = s.get('mode', 'castkit')
    if 'design' not in s:
        if mode == 'face':
            raise ValueError('New face: prepare the visual design first')
        if mode == 'castkit':
            identity = phrase(s, 'identity')
            if not anchor(identity):
                raise ValueError('State a recognizable facial shape and a located cue from the approved image')
        elif mode == 'seedcast' or (mode == 'studio' and not s.get('actor_image') and 'identity' not in s):
            if not relative(phrase(s, 'body')):
                raise ValueError('Describe the body as relationships between landmarks')
            if not (anchor(phrase(s, 'markers')) and match(phrase(s, 'face'), SHAPE)
                    and specific(s['face'])):
                raise ValueError('Name a characteristic face shape and an anatomically located cue')
        elif mode == 'studio' and 'identity' in s and not s.get('actor_image'):
            if not anchor(phrase(s, 'identity')):
                raise ValueError('Describe the new actor with a distinct, located facial feature')
        return {}
    d = s['design']
    if not isinstance(d, dict):
        raise ValueError('design must be one object')
    keys = ['function', 'pressure', 'habit', 'rest', 'proportion', 'feature', 'marker']
    if mode != 'face':
        keys += ['fit', 'back']
    if mode == 'seedcast':
        keys += ['gesture']
    b = {k: phrase(d, k) for k in keys}
    if not relative(b['proportion']):
        raise ValueError('design.proportion: compare two body landmarks, e.g. shoulders a little wider than hips')
    if not (specific(b['feature']) and match(b['feature'], SHAPE)):
        raise ValueError('design.feature: describe actual facial construction or graphic silhouette')
    if not anchor(b['marker']):
        raise ValueError('design.marker: locate an existing cue against an anatomical landmark')
    if mode != 'face':
        layers = d.get('dark_layers', False)
        if type(layers) is not bool:
            raise ValueError('design.dark_layers must be true or false')
        if layers:
            b['separation'] = phrase(d, 'separation')
        if 'wear' in d:
            b['wear'] = phrase(d, 'wear')
    return b


def apply(spec):
    """Only filmable evidence reaches the visual blocks. Keep the original input intact."""
    d = check(spec)
    if not d:
        return spec
    s = dict(spec)
    mode = s.get('mode', 'castkit')

    def extend(field, *keys):
        parts = [phrase(s, field)]
        for key in keys:
            if d.get(key) and d[key].casefold() not in ' '.join(parts).casefold():
                parts.append(d[key])
        s[field] = ' '.join(sentence(part) for part in parts)

    if mode == 'studio':
        # Use the visible part of a shared design without requesting a rear shot or performance.
        s.pop('markers', None)
        if 'identity' in s:
            extend('identity', 'proportion', 'feature', 'marker')
        else:
            for key, cues in [('body', ('proportion',)), ('face', ('feature', 'marker'))]:
                s.setdefault(key, d[cues[0]])
                extend(key, *cues)
        s.setdefault('outfit', d['fit'])
        extend('outfit', 'fit', 'separation', 'wear')
        return s
    if mode == 'castkit':
        extend('identity', 'proportion', 'feature', 'marker')
    else:
        extend('body', 'proportion')
        extend('face', 'feature', 'marker')
    if mode != 'face':
        extend('outfit', 'fit', 'separation', 'wear')
        extend('rear', 'back')
    if mode == 'seedcast':
        extend('stance', 'gesture')
        s['markers'] = 'the facial landmark described above'
    return s


def handoff(s):
    """Production notes only. Never paste this object into an image prompt."""
    d = check(s)
    if not d:
        raise ValueError('For an acting handoff supply design from the character record first')
    return {'identity': [d[k] for k in ('proportion', 'feature', 'marker')],
            'costume': [d[k] for k in ('fit', 'back', 'separation', 'wear') if k in d],
            'acting': {k:d[k] for k in ('function', 'pressure', 'habit', 'rest', 'gesture') if k in d}}
