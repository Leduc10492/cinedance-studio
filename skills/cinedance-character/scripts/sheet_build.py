"""Compose a casting sheet, neutral reference or studio portrait locally."""
from pathlib import Path
import sys
import json
import re

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'scripts'))
import character_design as design
import casting_flow

BLOCKS = json.loads((ROOT / 'references/joey-blocks.json').read_text(encoding='utf-8'))


def field(spec, key, default=None):
    x = spec.get(key, default)
    if not isinstance(x, str) or not x.strip() or any(c in x for c in '[]\r\n'):
        raise ValueError(f'{key} must be a filled, single-line visual description')
    return x.strip()


def flag(spec, key, default):
    x = spec.get(key, default)
    if type(x) is not bool:
        raise ValueError(f'{key} must be true or false')
    return x


def fill(template, *values):
    pieces = re.split(r'\[[^\[\]]+\]', template)
    if len(pieces) != len(values)+1:
        raise ValueError('template and field count disagree')
    return pieces[0] + ''.join(x + p for x,p in zip(values, pieces[1:]))


def flat_close(s):
    kind = field(s, 'medium', 'photo')
    if kind == 'drawn':
        ending = fill(BLOCKS['flat_drawn'],field(s,'style'))
    elif kind == 'photo':
        ending = BLOCKS['flat_photo']
    else:
        raise ValueError('medium: drawn or photo')
    return ending


def face(s):
    if flag(s, 'outfit_approved', False):
        raise ValueError('Use the approved image for the sheet or a controlled edit, not a new face.')
    who = ('the same character as the attached face reference' if flag(s, 'face_ref', False)
           else 'one character')
    return '\n\n'.join([
        'A straight-on vertical character headshot of '+who+
        ', from just above the crown to the upper chest. The face fills most of the frame.',
        ' '.join(field(s,k) for k in ('body','skin','face','eyes','hair')),
        field(s,'base_top','A plain crew-neck top.')+
        ' Head level, both ears equally visible where the hair permits, eyes to the viewer, mouth at rest.',
        flat_close(s)])


def castkit(s, selected=False):
    if not flag(s, 'outfit_approved', False):
        raise ValueError('Castkit needs the approved full-body outfit image before the sheet')
    variant = field(s, 'neckline')
    bottom = field(s, 'bottom', 'the shoes')
    if variant == 'collar':
        left = fill(BLOCKS['collar'], bottom, field(s, 'collar'))
    elif variant == 'open':
        left = fill(BLOCKS['open'], bottom)
    else:
        raise ValueError('neckline: collar or open')
    if 'neck_accessory' in s:
        left += ' ' + field(s, 'neck_accessory')
    ending = flat_close(s)
    scope = ('The first reference controls body proportions, wardrobe and footwear. '
             'The second reference controls face and bone structure only.' if flag(s,'face_ref',False)
             else 'Use the attached approved outfit image for identity, proportions and all garments.')
    if selected:
        scope = ('Use only the chosen actor from the attached casting image. The portrait fixes facial '
                 'structure, hair and identifying features. The two full figures fix build, clothing and shoes.'
                 if not flag(s,'face_ref',False) else
                 'The first image fixes the approved clothes, fit and shoes. The second image fixes the '
                 'selected actor, including facial features, hair, skin tone and proportions.')
        scope += (' Preserve the same person. Replace the source poses, crops, background, shadows, '
                  'colour cast and photographic texture with the neutral presentation specified here.')
    prompt = fill(BLOCKS['sheet'], scope, field(s,'identity'), field(s,'outfit'), left, bottom,
                  field(s,'rear'), field(s,'portrait_edge'), ending)
    return prompt + '\n\nKeep the left and center figures at identical body scale, with shoulders at the same height and feet on one baseline. Keep the background value and the same even lighting uniform across all three panels.'


def seedcast(s):
    if field(s,'medium','photo')!='photo' or flag(s,'face_ref',False) or flag(s,'outfit_approved',False):
        raise ValueError('This preset is for a new photographic character from text. Keep a known character in an edit.')
    who = field(s,'subject','person')
    if who not in ('woman','man','person'):
        raise ValueError('subject: woman, man or person')
    pron, possess = {'woman':('her','Her'),'man':('him','His'),'person':('them','Their')}[who]
    grain = field(s,'target','unspecified').casefold().replace(' ','') in ('muse','musevideo2','happywan','unspecified')
    film = BLOCKS['film_look']
    if flag(s,'grain',grain):
        film += ' '+BLOCKS['film_grain']
    return '\n\n'.join([
        fill(BLOCKS['film_open'],who), film, BLOCKS['film_text'], fill(BLOCKS['film_light'], pron),
        *[k.upper()+': '+field(s,k) for k in ('body','face','hair','outfit')],
        'LEFT PANEL: Crown to waist, body turned three-quarters toward frame right, near shoulder softly out of focus. Head turned back, eyes to the lens. A small triangle of light on the shadow cheek. '+field(s,'gaze'),
        'CENTER PANEL: Full body from the front, head to shoes with clear margins. Show both sides of the silhouette. '+field(s,'stance'),
        'RIGHT PANEL: Full body from the back, same height and scale as the center, head turned to frame right in clean profile. Arms clear of the torso. '+field(s,'rear'),
        BLOCKS['film_setting'], fill(BLOCKS['film_match'],possess,field(s,'markers'))])


def studio(s, refs):
    """Use the same photography text for hand-written prompts and CLI output."""
    source = (ROOT/'references/studio-lighting.md').read_text(encoding='utf-8')
    blocks = re.findall(r'^~~~text\n(.+?)\n~~~$', source, re.M | re.S)
    if len(blocks) != 1:
        raise ValueError('Expected exactly one studio photography block')
    photography = blocks[0]
    if flag(s, 'preserve_proportions', False):
        photography = photography.split(' with convincing adult proportions,')[0] + (
            '. Preserve the exact established proportions and silhouette.')
    header = ['One uninterrupted vertical, full-length colour photograph of a single standing performer.']
    if refs:
        header.append('Reference 1 fixes the exact face, hair, complexion, age and build. '
                      'Preserve this person and replace the source lighting, backdrop and framing.')
        if s['actor_view'] == 'seedcast':
            header.append('Take facial detail from the left portrait and body proportions from the middle figure.')
        elif s['actor_view'] == 'castkit':
            header.append('Take the face from the right portrait and the body scale from the middle figure.')
        if s['changed_outfit']:
            header.append('Reference 2 supplies the replacement outfit, fit and shoes only.')
        elif s['actor_view'] == 'seedcast':
            header.append('Match the clothes and footwear of the middle figure.')
        elif s['actor_view'] == 'castkit':
            header.append('Take the front garment shape and footwear from the left view.')
        else:
            header.append('Retain the clothes and footwear of reference 1.')
        if s.get('wardrobe_refs'):
            header.append('Use the remaining references only for garment construction, accessories '
                          'and specified props. Ignore any other faces.')
    else:
        field(s, 'outfit')
        if 'identity' not in s:
            field(s, 'hair')
    keys = ('identity', 'body', 'skin', 'face', 'eyes', 'hair', 'markers', 'outfit', 'pose', 'props')
    details = ' '.join(design.sentence(field(s, k)) for k in keys if k in s)
    return '\n\n'.join(part for part in (' '.join(header), photography, details) if part)


def render_step(step):
    if step.waiting:
        raise ValueError(step.name + ': wait for the user. Do not create a sheet.')
    prepared = design.apply(step.spec)
    if step.name == 'studio':
        return studio(prepared, step.references)
    if step.name=='castkit':
        return castkit(prepared,selected=bool(step.references))
    return {'seedcast':seedcast,'face':face}[step.name](prepared)


def build(s):
    return render_step(casting_flow.step(s))


def stage(s):
    step=casting_flow.step(s)
    result = {'stage':step.name, 'waiting':step.waiting, 'references':list(step.references),
              'prompt':None if step.waiting else render_step(step)}
    if step.name == 'studio':
        result['aspect_ratio'] = '2:3'
    return result


if __name__=='__main__':
    if len(sys.argv) not in (2,3) or (len(sys.argv)==3 and sys.argv[2] not in ('--handoff','--stage')):
        sys.exit('usage: sheet_build.py sheet.json [--handoff | --stage]')
    try:
        s = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
        if sys.argv[2:]==['--stage']:
            print(json.dumps(stage(s), ensure_ascii=False, indent=2))
        else:
            step=casting_flow.step(s)
            text=render_step(step)
            print(json.dumps(design.handoff(step.spec), ensure_ascii=False, indent=2)
                  if len(sys.argv)==3 else text)
    except (ValueError,OSError) as e:
        sys.exit('Sheet: '+str(e))
