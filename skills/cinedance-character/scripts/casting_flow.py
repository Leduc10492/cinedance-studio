"""Select one character-asset step. No IO, billing, or implicit user approvals."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    name: str
    spec: dict
    references: tuple = ()
    waiting: bool = False


def label(value, key):
    if (not isinstance(value, str) or not value.strip() or
            value.strip().casefold() in ('none', 'null', 'unknown', 'pending', 'tbd', '待定')
            or any(c in value for c in '\n\r[]')):
        raise ValueError('Expected a specific casting '+key)
    return value.strip()


def ticket(record):
    if not isinstance(record, dict):
        raise ValueError('A confirmed selection must identify project, role, and image')
    return tuple(label(record.get(k),k) for k in ('project', 'role', 'image'))


def studio_step(s, actor=None, changed_outfit=None):
    """Studio references always start with the actor. Other images cannot recast them."""
    if s.get('medium', 'photo') != 'photo':
        raise ValueError('The blue-grey studio preset is photographic. Keep drawn work in its own style.')
    if 'actor_image' in s:
        if actor is not None:
            raise ValueError('Use one actor source only')
        actor = label(s['actor_image'], 'actor_image')
    view = s.get('actor_view', 'single')
    if view not in ('single', 'seedcast', 'castkit'):
        raise ValueError('actor_view: single, seedcast or castkit')
    extra = s.get('wardrobe_refs', [])
    if not isinstance(extra, list):
        raise ValueError('wardrobe_refs must be an ordered list of clothing or prop images')
    if not actor and (extra or view != 'single' or s.get('face_ref') or s.get('outfit_approved')):
        raise ValueError('Provide the actual actor_image or the confirmed casting record')
    refs = [actor] if actor else []
    if changed_outfit:
        refs.append(changed_outfit)
    refs.extend(label(item, 'wardrobe reference') for item in extra)
    if len(set(refs)) != len(refs):
        raise ValueError('Each studio reference must have a distinct source')
    prepared = dict(s, actor_image=actor, actor_view=view, changed_outfit=bool(changed_outfit))
    return Step('studio', prepared, tuple(refs))


def step(spec):
    """The caller supplies an actual user selection, never model preference or elapsed time."""
    if not isinstance(spec, dict):
        raise ValueError('Expected one sheet specification')
    s=dict(spec)
    # Resolve only an explicit output choice. Source names and scene lighting never select a mode.
    if isinstance(s.get('mode'), str):
        mode = s['mode'].strip().casefold()
        if mode in ('影棚布光', '摄影棚布光', '蓝灰棚', '蓝灰棚布光', '蓝灰摄影棚', '蓝灰影棚'):
            mode = 'studio'
        elif mode in ('中性灰底', '标准中性灰底', '中性灰三视图', 'castkit v1'):
            mode = 'castkit'
        elif mode in ('joey seedcast', 'seedcast v2', '胶片选角', '胶片版'):
            mode = 'seedcast'
        s['mode'] = mode
    kind=s.get('medium','photo')
    if kind not in ('photo','drawn'):
        raise ValueError('medium: photo or drawn')
    # Keep older, explicitly approved inputs and the single-stage tools available.
    # A pending casting record always takes precedence over those shortcuts.
    if 'casting' not in s:
        mode=s.get('mode')
        if mode == 'studio':
            return studio_step(s)
        if mode is None:
            if kind=='drawn' or s.get('outfit_approved') is True:
                mode='castkit'
            elif s.get('face_ref') is True:
                raise ValueError('Reuse the chosen face in a wardrobe edit before building the sheet')
            else:
                mode='seedcast'
        if mode not in ('face','seedcast','castkit'):
            raise ValueError('mode: face, castkit, seedcast or studio')
        return Step(mode,dict(s,mode=mode))

    casting=s.pop('casting')
    if s.get('mode') == 'studio' and 'actor_image' in s:
        raise ValueError('With a casting record, use its selected image exclusively')
    if kind!='photo' or not isinstance(casting,dict):
        raise ValueError('Casting is an object for a new live-action character')
    for key in ('project','role'):
        label(casting.get(key),key)
    if set(casting)-{'project','role','image','selection','wardrobe','outfit_image'}:
        raise ValueError('Unknown casting field. Use project, role, image, selection and wardrobe.')
    if s.get('face_ref',False) is not False or s.get('outfit_approved',False) is not False:
        raise ValueError('Casting references come from the chosen candidate, not legacy approval flags')
    if 'image' not in casting:
        if any(k in casting for k in ('selection','wardrobe','outfit_image')) or s.get('mode') not in (None,'seedcast','studio'):
            raise ValueError('Show the candidate image before recording a selection')
        if s.get('mode') == 'studio':
            return studio_step(s)
        return Step('seedcast',dict(s,mode='seedcast'))
    project, role, image=ticket(casting)
    selection=casting.get('selection')
    if selection is None:
        return Step('await_selection',{},(image,),True)
    if ticket(selection)!=(project,role,image):
        raise ValueError('Selection belongs to another project, character or candidate. Confirm the current image.')
    if selection.get('confirmed_by_user') is not True:
        return Step('await_selection',{},(image,),True)
    if s.get('mode') not in (None,'seedcast','castkit','studio'):
        raise ValueError('Do not recast the selected actor')
    wardrobe=casting.get('wardrobe','as_shown')
    if wardrobe not in ('as_shown','change'):
        raise ValueError('wardrobe: as_shown or change')
    refs=(image,)
    if wardrobe=='change':
        if 'outfit_image' not in casting:
            return Step('await_outfit',{},refs,True)
        outfit=casting['outfit_image']
        if not isinstance(outfit,dict) or outfit.get('actor_image')!=image:
            raise ValueError('Use the outfit approved for the selected actor')
        if outfit.get('approved') is not True:
            return Step('await_outfit',{},refs,True)
        outfit_ref=label(outfit.get('image'),'outfit image')
        if outfit_ref==image:
            raise ValueError('A changed outfit needs its own image')
        refs=(outfit_ref,image)
    elif 'outfit_image' in casting:
        raise ValueError('Specify wardrobe=change to use a separate outfit image')
    if s.get('mode') == 'studio':
        return studio_step(s, image, refs[0] if wardrobe == 'change' else None)
    # Reuse only observable cues. Never pass the studio, grade, gaze, pose or gestures.
    identity=[label(s.get(k),k) for k in ('body','face','hair')]
    if 'design' not in s:
        identity.append(label(s.get('markers'),'markers'))
    locked={k:s[k] for k in ('outfit','rear','neckline','collar','bottom','neck_accessory',
                              'portrait_edge','design') if k in s}
    locked.update(mode='castkit',medium='photo',outfit_approved=True,
                  face_ref=len(refs)==2,identity=' '.join(t.rstrip('.')+'.' for t in identity))
    return Step('castkit',locked,refs)
