#!/usr/bin/env python3
"""cd 1.2.4: turn the latest build of a scene into the params of one Higgsfield video generation.

    python3 -I hf_request.py SPEC_OR_ID --assets assets.json [--out DIR] [--model seedance_2_5]
                             [--resolution 480p] [--no-audio] [--draft] [--folder FOLDER_ID] [--write FILE]
                             [--allow-stale] [--latest]

One binding per picture, never two (the owner's rule):
  - a tag that is already an asset on Higgsfield (`asset` in assets.json) is referenced by that asset only,
    `<<<asset id>>>` in the prompt, and nothing is attached for it;
  - only a tag with no asset gets its picture attached (`media` + `kind` image or video): it goes into `medias`
    in the order of <id>.refs.txt and the prompt names it @Image1, @Video1 ...;
  - a tag with neither is listed as missing and no params are written (exit 2).

assets.json: {"@char_a_v1": {"asset": "<uuid>"}, "@loc_room_v1": {"media": "<uuid>", "kind": "image"}, ...}
cd 1.2.5: the request is made only from the build of the spec as it is now. When the last build was blocked, or the
spec, its acting file or its bible changed after the latest bundle was built, no params are written (exit 3);
--allow-stale uses the latest bundle as it was built.
cd 1.2.6: called with an id, the spec the bundle was built from is looked up beside the build folder and checked the
same way. When <id>.final.* exists (the delivery) and is not the latest build, no params are written (exit 3): deliver
again, or --latest. The resolution is the spec's `resolution` when the spec states one (--resolution wins); a spec
that states none sends none, and a line says so. --no-audio sets generate_audio to false.

Standard library only. Prints the params as JSON (or writes them with --write) and one line per tag.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asset_registry as AR


def latest_bundle(out, sid):
    best, bv = None, -1
    for p in glob.glob(os.path.join(out, sid + '*.prompt.txt')):
        name = os.path.basename(p)[:-len('.prompt.txt')]
        if '.blocked' in name or name.endswith('.final') or name.endswith('_en'):
            continue
        m = re.fullmatch(re.escape(sid) + r'(?:_v(\d+))?', name)
        if not m:
            continue
        v = int(m.group(1) or 1)
        if v > bv:
            best, bv = name, v
    return best


def spec_stamp(path):
    """cd 1.2.5: the same stamp g40.py writes beside a bundle (<bundle>.spec.md5): the spec, its acting file and its bible,
    each with the md5 of its content (JSON in a canonical form). Keep the two functions the same."""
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


def stale_reasons(spec_path, out, sid, name):
    """Why the bundle `name` is not the build of the spec as it is now ([] when it is): the last build was blocked, or the
    spec, its acting file or its bible changed after the bundle was built."""
    why = []
    ppath = os.path.join(out, name + '.prompt.txt')
    bp = os.path.join(out, sid + '.blocked.prompt.txt')
    try:
        if os.path.getmtime(bp) >= os.path.getmtime(ppath):
            why.append('the last build of this spec was blocked (%s names the fields), so %s is an earlier build'
                       % (os.path.basename(bp), os.path.basename(ppath)))
    except OSError:
        pass
    try:
        with open(os.path.join(out, name + '.spec.md5'), encoding='utf-8') as f:
            old = f.read()
    except OSError:
        old = None
    if old is not None and spec_path:
        def rows(t):
            return dict((ln.split('  ', 1)[1], ln.split('  ', 1)[0]) for ln in (t or '').splitlines() if '  ' in ln)
        o, n = rows(old), rows(spec_stamp(spec_path))
        ch = [k + (' (missing)' if n.get(k) == 'missing' else ' (new)' if k not in o else ' (no longer read)' if k not in n else '')
              for k in list(dict.fromkeys(list(o) + list(n))) if o.get(k) != n.get(k)]
        if ch:
            why.append('%s changed after %s was built' % (', '.join(ch), os.path.basename(ppath)))
    return why


def stamped_spec(out, name):
    """cd 1.2.6: the spec file the bundle `name` was built from, looked up beside the build folder: (path or None,
    the name the stamp gives or None). The first line of <bundle>.spec.md5 names the spec."""
    try:
        with open(os.path.join(out, name + '.spec.md5'), encoding='utf-8') as f:
            first = f.readline()
    except OSError:
        return None, None
    if '  ' not in first:
        return None, None
    nm = first.split('  ', 1)[1].strip()
    p = os.path.join(os.path.dirname(os.path.abspath(out)), nm)
    return (p if os.path.isfile(p) else None), nm


def not_the_delivery(out, sid, name):
    """cd 1.2.6: '' when there is no delivery or the delivery is the bundle `name`; else what differs."""
    def read(n, ext):
        try:
            with open(os.path.join(out, n + ext), 'rb') as f:
                return f.read()
        except OSError:
            return None
    fin = read(sid + '.final', '.prompt.txt')
    if fin is None:
        return ''
    diff = []
    if AR.saved_snapshot(out, sid + '.final') != AR.saved_snapshot(out, name):
        diff.append('project asset versions')
    if fin != read(name, '.prompt.txt'):
        diff.append('the prompt')
    fp, bp = read(sid + '.final', '.payload.json'), read(name, '.payload.json')
    if fp is not None and bp is not None and fp != bp and not diff:
        diff.append('the settings of the call')
    return ' and '.join(diff)


ref_order = AR.ref_order


def main(argv=None):
    ap = argparse.ArgumentParser(prog='hf_request.py', description=__doc__.split('\n')[0])
    ap.add_argument('spec', help='the spec file, or the scene id')
    ap.add_argument('--assets', help='assets.json: per @tag an `asset` id, or a `media` id with `kind`')
    ap.add_argument('--out', help='the build folder (out/ beside the spec by default)')
    ap.add_argument('--model', default='seedance_2_5')
    ap.add_argument('--resolution', help="the request's resolution (the spec's `resolution` by default, when it states one)")
    ap.add_argument('--no-audio', action='store_true', help='generate_audio false')
    ap.add_argument('--latest', action='store_true',
                    help='make the request from the latest build though <id>.final.* (the delivery) is an earlier one')
    ap.add_argument('--draft', action='store_true')
    ap.add_argument('--folder', help='Higgsfield folder id')
    ap.add_argument('--write', help='write the params here instead of printing them')
    ap.add_argument('--allow-stale', action='store_true',
                    help='make the request from the latest bundle though the spec changed after it or the last build was blocked')
    a = ap.parse_args(argv)

    spec_path = None
    if a.spec.endswith('.json') and os.path.exists(a.spec):
        with open(a.spec, encoding='utf-8') as fh:
            sid = json.load(fh).get('id') or os.path.splitext(os.path.basename(a.spec))[0]
        out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.spec)), 'out')
        spec_path = a.spec
    else:
        sid, out = a.spec, a.out or 'out'
    name = latest_bundle(out, sid)
    if not name:
        print('hf_request: no built prompt for %s in %s; build first' % (sid, out))
        return 2
    # cd 1.2.5: a request is made only from the build of the spec as it is now
    stamp_path = os.path.join(out, name + '.spec.md5')
    if not spec_path:
        # cd 1.2.6: called with an id: the spec is the one the stamp names, beside the build folder
        spec_path, stamped = stamped_spec(out, name)
        if not spec_path and stamped and not a.allow_stale:
            print('hf_request: NO request written. Called with an id, and the spec %s that %s was built from is not in %s, so '
                  'the bundle cannot be checked against it. Pass the spec file (--allow-stale uses %s as it was built).'
                  % (stamped, name, os.path.dirname(os.path.abspath(out)), name))
            return 3
    if not os.path.exists(stamp_path):
        print('hf_request: %s has no stamp (built before 1.2.5), so it is NOT checked against the spec. Build the spec again '
              'to stamp it.' % name)
    why = stale_reasons(spec_path, out, sid, name)
    if why and not a.allow_stale:
        print('hf_request: NO request written. %s. Build the spec again first (--allow-stale uses %s as it was built).'
              % ('; '.join(why), name))
        return 3
    if why:
        print('hf_request: --allow-stale: %s is used as it was built (%s).' % (name, '; '.join(why)))
    nd = not_the_delivery(out, sid, name)
    if 'project asset versions' in nd:
        print('hf_request: asset versions differ from the delivery. Deliver again before making a request.')
        return 3
    if nd and not a.latest:
        print('hf_request: NO request written. %s.final.* (the delivery) and the latest build %s differ in %s. Deliver again '
              '(g40.py deliver) so that what was delivered is what is requested, or pass --latest to use %s.'
              % (sid, name, nd, name))
        return 3
    if nd:
        print('hf_request: --latest: %s is used; %s.final.* is an earlier build (%s differs).' % (name, sid, nd))
    with open(os.path.join(out, name + '.prompt.txt'), encoding='utf-8') as fh:
        prompt = fh.read()
    with open(os.path.join(out, name + '.settings.json'), encoding='utf-8') as fh:
        settings = json.load(fh)
    rpath = os.path.join(out, name + '.refs.txt')
    order = ref_order(rpath) if os.path.exists(rpath) else list(settings.get('references') or [])
    try:
        project = AR.guard_bundle(settings, spec_path, a.assets)
        if project:
            AR.check(not project.meta.get('offline'), 'offline project: no generation request')
            AR.check(os.path.isfile(rpath) and order == settings.get('references'),
                     'missing references or order differs from the build')
            reg = project.records
            a.assets = str(project.root / 'assets.json')
        else:
            if not a.assets:
                print('hf_request: provide --assets for an unmanaged project')
                return 2
            with open(a.assets, encoding='utf-8-sig') as fh:
                reg = json.load(fh)
            AR.check(not isinstance(reg, dict) or '_project' not in reg, 'unexpected managed project')
    except AR.AssetError as e:
        print('hf_request: NO request written. %s' % e)
        return 3
    except (OSError, ValueError) as e:
        print('hf_request: the assets file %s could not be read (%s).' % (a.assets, e))
        return 2
    FORM = '{"@tag": {"asset": "<asset id>"}} or {"@tag": {"media": "<media id>", "kind": "image"}}'
    if not isinstance(reg, dict) or any(not isinstance(v, dict) for v in reg.values()):
        bad = '' if not isinstance(reg, dict) else ', '.join(k for k, v in reg.items() if not isinstance(v, dict))[:120]
        print('hf_request: %s is not in the form this script reads%s. Each tag needs an object: %s. A bare id does not say '
              'whether it is an asset or an uploaded picture.' % (a.assets, (' (%s)' % bad) if bad else '', FORM))
        return 2

    used = [t for t in order if re.search(re.escape(t) + r'(?![A-Za-z0-9_-])', prompt)]
    extra = sorted(set(re.findall(r'@[A-Za-z][A-Za-z0-9_-]*', prompt)) - set(order))
    if project and (extra or used != order):
        print('hf_request: prompt and registered references disagree')
        return 3
    medias, rows, missing = [], [], []
    slot = {'image': 0, 'video': 0}
    swap = {}
    for tag in used + extra:
        r = reg.get(tag) or {}
        if project and (not project.active(tag) or r.get('conflict') or (r.get('asset') and (
                not r.get('higgsfield_root_id') or r['higgsfield_root_id'] != project.meta.get('higgsfield_root_id')))):
            print('hf_request: %s needs a verified, approved binding in this project' % tag)
            return 3
        if r.get('asset'):
            swap[tag] = '<<<%s>>>' % r['asset']
            rows.append('%-36s asset   %s (referenced in the prompt; nothing attached)' % (tag, r['asset']))
        elif r.get('media'):
            kind = (r.get('kind') or 'image').lower()
            if kind not in slot:
                print('hf_request: %s: kind must be image or video, not %s' % (tag, kind))
                return 2
            slot[kind] += 1
            name_ = '@%s%d' % ('Image' if kind == 'image' else 'Video', slot[kind])
            swap[tag] = name_
            medias.append({'role': kind + '_references', 'value': r['media']})
            rows.append('%-36s attach  %s as %s' % (tag, r['media'], name_))
        else:
            missing.append(tag)
    if missing:
        print('hf_request: no asset and no picture for: %s; add them to %s' % (', '.join(missing), a.assets))
        return 2
    # the longest tag first, so @a_v1 never eats the start of @a_v12
    for tag in sorted(swap, key=len, reverse=True):
        prompt = re.sub(re.escape(tag) + r'(?![A-Za-z0-9_-])', lambda _m, s=swap[tag]: s, prompt)

    params = {'model': a.model, 'prompt': prompt, 'duration': int(settings.get('duration') or 5),
              'aspect_ratio': settings.get('aspect') or '16:9',
              'generate_audio': str(settings.get('audio', 'on')).startswith('on') and not a.no_audio}
    if medias or any(v.startswith('<<<') for v in swap.values()):
        params['mode'] = 'omni_reference'
    if medias:
        params['medias'] = medias
    # cd 1.2.6: the spec's resolution goes into the request when the spec states one; the engine's own default (1080p in
    # settings.json) is not sent for a spec that states none, so a request never asks for more than the user did
    stated = None
    if spec_path:
        try:
            with open(spec_path, encoding='utf-8-sig') as fh:
                stated = json.load(fh).get('resolution')
        except (OSError, ValueError, AttributeError):
            stated = None
    res_line = None
    if a.resolution:
        params['resolution'] = a.resolution
        if stated and stated != a.resolution:
            res_line = 'resolution %s from --resolution (the spec says %s)' % (a.resolution, stated)
    elif isinstance(stated, str) and stated.strip():
        params['resolution'] = settings.get('resolution') or stated
    else:
        res_line = ('no resolution in the request: the spec states none, so the platform\'s default applies. Write '
                    '"resolution" in the spec or pass --resolution to set it.')
    if a.draft:
        params['draft'] = True
    if a.folder:
        params['folder_id'] = a.folder
    print('%s: %d tag(s): %d by asset, %d attached' % (name, len(swap), sum(v.startswith('<<<') for v in swap.values()), len(medias)))
    for r in rows:
        print('  ' + r)
    if res_line:
        print('  ' + res_line)
    if a.write:
        with open(a.write, 'w', encoding='utf-8') as fh:
            json.dump(params, fh, ensure_ascii=False, indent=1)
        print('wrote %s (%d characters of prompt)' % (a.write, len(prompt)))
    else:
        print(json.dumps(params, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except AR.AssetError as e:
        sys.exit('hf_request: NO request written. ' + str(e))
