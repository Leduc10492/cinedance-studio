"""Single-session Quick: check the request, call g40.build_one once, verify its actual bundle.
No prompt templates, second draft, model calls, media jobs or agent dispatch live here.
"""
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import time

from audit import field_checks
from routing import story_in_request, RANGE, plan, route, route_fields, split, check_dialogue

# Keep common Chinese numbered attachment names as well as literal ASCII handles.
TAG = re.compile(r'(?<![A-Za-z0-9_.])@(?:[A-Za-z0-9_-]+|(?:图片?|视频|音频|角色|场景|道具|素材|参考图)\d+)')

SKILLS = Path(__file__).resolve().parents[2]
SCENE = SKILLS / 'cinedance-scene' / 'scripts'
BUILD = 'quick-native'


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def text(val, path):
    require(isinstance(val, str) and val.strip() and '\n' not in val, path + ' needs a single nonempty line')
    return val


def pair(val, path):
    if isinstance(val, dict):
        val = [val.get('en'), val.get('zh')]
    require(isinstance(val, list) and len(val) == 2, path + ' needs [English, 中文]')
    for part in val:
        text(part, path)
    return val[1]


def sec(v, path):
    require(type(v) in (int, float) and 0 <= v <= 60 and round(v, 4) == v, path + ' needs seconds (up to four decimals)')
    return v


def dump(path, doc):
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha_text(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def lock_source(part, value, via, request, originals):
    # Only the caller can supply independent originals. Never open paths
    # from untrusted prompt text or from a draft.
    if via == 'request.txt':
        source = request
        require(value in source, 'locked ' + part + ' is absent from request.txt')
        if part == 'story':
            require(story_in_request(source, value),
                    'unmarked story in request.txt: use authored treatment, or bind a confirmed --original')
    else:
        source = (originals or {}).get(via)
        require(isinstance(source, str) and value in source,
                'unverified ' + part + '_source: supply the matching --original or project source')
    return dict(source=via, sha256=sha_text(source), value_sha256=sha_text(value))


def opening(d, request, originals=None):
    sources = {}
    opts = d.get('delivery', {})
    style, tr = d.get('style_prefix'), d.get('treatment') or {}
    for part, value in [('style', style), ('story', opts.get('story_verbatim'))]:
        via = opts.get(part + '_source')
        if 'omit_' + part in opts:
            text(opts['omit_' + part], 'reason for omission')
            require(not via and not value, 'ambiguous omission of ' + part)
        elif via or (part == 'story' and value):
            text(via, part + '_source')
            text(value, part)
            sources[part] = lock_source(part, value, via, request, originals)
        elif part == 'style':
            text(style, 'style_prefix')
            # A shared tonal/texture sentence is sufficient for any medium. Preserve
            # approved text and allow earlier scene specs to replay without migration.
            body = style[len('Style：'):]
            phrases = [v for v in re.split(r'[。；，、,;]', body) if v.strip()]
            require(style.startswith('Style：') and style.endswith('。') and len(phrases) > 1,
                    'style_prefix needs the shared tone and texture, or a verbatim source')
            if any('light' in b for b in d['beats']):
                labels = {v.strip() for v in re.findall(r'([A-Za-z][A-Za-z ]*)[：:]', style)}
                extra = labels - {'Style', 'Color', 'Surface realism'}
                require(not extra, 'move shot-specific clauses out of style_prefix: ' + ', '.join(sorted(extra)))
                for item in [d['place'], *d['beats']]:
                    light = item.get('light')
                    if isinstance(light, str) and compact(light):
                        require(compact(light) not in compact(style), 'keep local lighting out of style_prefix')
        else:
            fields = ['intent', 'mood', 'look', 'key_image']
            if d.get('drama', bool(d['cast'])):
                fields += ['stakes', 'subtext', 'peak']
            for key in fields:
                text(tr.get(key), 'treatment.' + key)
            require(len(set(tr[k] for k in fields)) == len(fields), 'repeated treatment fields')
    return dict(style='verbatim' if opts.get('style_source') else 'authored' if style else 'omitted',
                story='verbatim' if opts.get('story_verbatim') else 'omitted' if opts.get('omit_story') else 'authored',
                sources=sources, supplied=list(tr), request_sha256=sha_text(request))


def voice_roles(doc, acting_beats):
    """A whole-scene voice is still a speaking role, but has no position on set."""
    explicit = doc.get('delivery', {}).get('voice_only', [])
    require(isinstance(explicit, list) and all(isinstance(p, str) and p in doc.get('people', {}) for p in explicit), 'unknown voice_only role')
    voices = set(explicit)
    spoken = {}
    for ab in acting_beats:
        lines = ab.get('say', [])
        for line in [lines] if isinstance(lines, dict) else lines:
            spoken.setdefault(line.get('who'), []).append(line.get('vo') is True)
    visible = {b.get('who') for b in doc['beats']}
    visible.update(b.get('with') for b in doc['beats'] if isinstance(b.get('with'), str))
    visible.update(b.get('to') for b in doc['beats'] if b.get('exchange'))
    blocking = doc.get('blocking') or {}
    visible.update(m.get('who') for m in blocking.get('moves', []))
    for tag, start in blocking.get('start', {}).items():
        if (start.get('at') if isinstance(start, dict) else start) != 'off':
            visible.add(tag)
    for tag, person in doc.get('people', {}).items():
        # For existing drafts, infer only from an explicit whole-role description
        # corroborated by all cues. One VO line alone is never enough.
        if (tag not in visible and spoken.get(tag) and all(spoken[tag]) and isinstance(person.get('design'), str) and
                re.fullmatch(r'(?:仅有画外声|仅画外音|全程画外音|只闻其声)(?:，画面不出现本人)?。?', person.get('design') or '')):
            voices.add(tag)
    for tag in sorted(voices):
        require(all(spoken.get(tag, [])), tag + ' voice_only requires vo:true on every line')
        require(tag not in visible, tag + ' voice_only conflicts with picture or blocking')
        doc.setdefault('blocking', {}).setdefault('start', {}).setdefault(tag, dict(at='off'))
    return sorted(voices)


def prepare(request, original, workflow, registered=(), *, originals=None):
    d = copy.deepcopy(original)
    require(isinstance(d, dict) and not any(k.startswith('_') for k in d), 'expected a scene spec without internal keys')
    for k, v in dict(quick=True, mode='scene', lang='zh', rewrite='advise', cuts='authored', opener=False).items():
        require(d.setdefault(k, v) == v, 'Quick requires %s=%s' % (k, v))
    require(not (set(d) & {'brief', 'shots', 'bible', 'continues', 'writer'}) and
            (d.get('force') or {}).get('mode', 'scene') == 'scene', 'supply one self-contained scene spec')
    require(re.fullmatch(r'[\w-]{1,100}', d.setdefault('id', 'take')), 'id must be a simple filename stem')
    beats = d.get('beats')
    require(isinstance(beats, list) and beats, 'expected native beats[]')
    d.setdefault('cd_lens', False)
    d.setdefault('camera_style', 'plan')
    people = d.get('people', {})
    roster = set(d.setdefault('cast', list(people)))
    if registered:
        roster.update(d.get('extras', []))
        roster.update(f['who'] for f in d.get('far', []) if f.get('who'))
    require(roster == set(people), 'cast must list the supplied people')
    require(d.get('medium') in ('photo', 'drawn'), 'medium must be photo or drawn')
    for k in ('aspect', 'end', 'continuity'):
        text(d.get(k), k)
    if not d.get('silent'):
        text(d.get('sound'), 'sound')
    require(d.get('budget') is None, 'Quick keeps the full text. Shorten deliberately before rebuilding.')
    place = d.get('place', {})
    text(place.get('name'), 'place.name')
    text(place.get('map'), 'place.map')
    require(place.get('light'), 'specify the actual source and lighting in place.light')
    opened = opening(d, request, originals)
    opts = d.get('delivery', {})
    refs = list(dict.fromkeys([*TAG.findall(request), *registered]))
    require(set(d.setdefault('elements', refs)) == set(refs), 'elements must match the source tags')
    for ref in d.get('refs', []):
        if ref.get('role') == 'voice':
            text(ref.get('what'), 'voice reference scope')
            require(not d.get('silent'), 'voice reference on a silent scene')
    for word in opts.get('keep', []):
        require(text(word, 'keep') in request, 'locked control absent from request')
    ignored = []
    for item in opts.get('non_dialogue', []):
        text(item.get('reason'), 'non_dialogue.reason')
        require(text(item.get('text'), 'non_dialogue.text') in request, 'missing non-dialogue text')
        ignored.append(item['text'])

    a = d.get('acting', {})
    require(isinstance(a, dict), 'inline acting required')
    extra = a.get('beats', [{} for _ in beats])
    require(len(extra) == len(beats), 'acting.beats must align with beats')
    names = {}
    if people:
        require(set(a.get('people', {})) == set(people) and 'beats' in a, 'acting.people and acting.beats required')
        if opened['story'] == 'authored' or 'direction' in d:
            text(d.get('direction'), 'direction')
    for p, person in people.items():
        require(re.fullmatch(r'@\w+', p, re.ASCII), 'use @id for the cast key and put the literal attachment tag in sheet')
        names[p] = text(person.get('name'), p + '.name')
        if p in refs or person.get('sheet'):
            require(person.get('sheet', p) in refs, 'unbound character sheet')
            require(p not in refs or person.get('sheet', p) == p, 'ambiguous cast key and sheet')
        else:
            text(person.get('design'), p + '.design')
        rec = a['people'][p]
        pair(rec.get('want'), p + '.want')
        for k in ('against', 'tactic', 'eyes'):
            pair(rec.get('task', {}).get(k), p + '.task.' + k)
    require(len(set(names.values())) == len(names), 'cast names must be distinct')
    for key, item in d.get('things', {}).items():
        text(item.get('name'), key + '.name')
        if item.get('sheet'):
            # The reference table takes object sheets from the prop inventory, even without a change of state.
            d.setdefault('props', {}).setdefault(key, {})
        else:
            text(item.get('design'), key + '.design')

    opened['voice_only'] = voice_roles(d, extra)
    if opened['voice_only']:
        d.setdefault('delivery', {})['voice_only'] = opened['voice_only']
    numbered = split(request)
    require(not numbered or workflow == 'compiler' and len(numbered) == len(beats), 'preserve the original shot count in Compiler')
    rows, spoken, groups = [], [], []
    cursor = pos = 0
    for i, (b, ab) in enumerate(zip(beats, extra)):
        name = 'shot %d ' % (i + 1)
        raw = numbered[i] if numbered else b.get('source') or (request if len(beats) == 1 else '')
        if numbered and b.get('source'):
            require(raw == b['source'].strip(), name + 'source differs from numbered request')
        start = cursor
        cursor = round(start + sec(b.get('t'), name + 'duration'), 4)
        require(cursor > start, name + 'needs positive length')
        if workflow == 'compiler':
            at = request.find(raw, pos)
            require(raw.strip() and at >= pos, name + 'supply verbatim source in order')
            pos = at + len(raw)
            lock = RANGE.match(raw.lstrip(' \t（([【'))
            if lock:
                require((start, cursor) == tuple(map(float, lock.groups())), name + 'changed locked cuts')
        text(b.get('composition'), name + 'composition')
        if 'light' in b:
            text(b['light'], name + 'light')
            require(compact(b['light']), name + 'light needs a visible result')
        if i + 1 < len(beats):
            text(b.get('cut_on'), name + 'cut_on')
        require((b.get('force') or {}).get('size'), name + 'force.size required')
        require(not any(k in b for k in ('say', 'face', 'listens', 'by', 'sfx')), name + 'performance belongs in acting.beats')
        for k in ('who', 'to', 'with'):
            if b.get(k):
                require(b[k] in people, name + 'unknown ' + k)
        action = b.get('do', '')
        if not isinstance(action, str):
            action = pair(action, name + 'do')
        if not b.get('exchange'):
            text(action, name + 'do')
        need = route_fields(dict(ab, fight=b.get('exchange')), raw, action)
        if b.get('who') and not need:
            need = ['acting']
        if 'fight' in need:
            require(b.get('exchange') and b.get('who') and b.get('to') and b['who'] != b['to'],
                    name + 'requires exchange and two actors')
            card = b['exchange']
            require(card.get('blows') or card.get('grab') or card.get('code'), name + 'empty contact card')
            moments = [hit.get('t') for hit in card.get('blows', [])]
            moments.extend(g[0] if isinstance(g, list) else g.get('t') for g in card.get('grab', []))
            if card.get('contact') is not None:
                moments.append(card['contact'])
            for t in moments:
                require(start <= sec(t, name + 'contact') < cursor, name + 'contact outside shot')
        if not people and not b.get('who') and not ab and 'fight' not in need and not spoken:
            need = []  # silent objects, signs, visible writing and photographed faces
        if 'acting' in need:
            require(people and ab and any(ab.get(k) for k in ('face', 'say', 'by', 'leak', 'turn', 'lands', 'listens', 'react')),
                    name + 'missing performance in acting.beats')
        if ab.get('face'):
            pair(ab['face'], name + 'face')
        if ab.get('sfx'):
            pair(ab['sfx'], name + 'sfx')
        for k in ('by', 'leak', 'lands', 'turn'):
            if k in ab:
                cue = ab[k]
                when = cue.get('t') if isinstance(cue, dict) else cue[0]
                require(start <= sec(when, name + k) < cursor, name + k + ' outside shot')
        if d.get('silent'):
            require(not (d.get('sound') or ab.get('say') or ab.get('sfx')), 'silent clip contains audio')
        lines = ab.get('say', [])
        if isinstance(lines, dict):
            lines = [lines]
        part = []
        for ln in lines:
            speaker, other = ln.get('who'), ln.get('to')
            require(speaker in people and 'to' in ln and (other is None or other in people and other != speaker), name + 'check who/to')
            pair(a['people'][speaker].get('voice'), speaker + '.voice')
            pair(ln.get('how'), name + 'how')
            t, end = sec(ln.get('t'), name + 'say.t'), sec(ln.get('until'), name + 'until')
            require(start <= t < end <= cursor and (not spoken or t >= spoken[-1]['until']), name + 'speech overlap or outside its shot')
            if other:
                reaction = ln.get('listen')
                require(isinstance(reaction, list) and len(reaction) == 2 and t <= sec(reaction[0], 'listen') < cursor,
                        name + 'listen needs [absolute second, visible response] within this shot')
                text(reaction[1], 'listen')
            else:
                require(not ln.get('listen'), name + 'no listener on a monologue')
            g = ln.get('group', 1)
            require(type(g) == int and max(1, len(groups)) <= g <= len(groups) + 1, name + 'invalid dialogue group')
            if g > len(groups):
                groups.append(dict(group=g, at=t))
            groups[-1]['until'] = end
            part.append(dict(who=names[speaker], line=text(ln.get('line'), 'line'), until=end))
        if workflow == 'compiler':
            check_dialogue(raw, part, ignored, names.values())
        spoken.extend(part)
        rows.append(dict(n=i + 1, source=raw, start=start, end=cursor, required=need, executed=[]))
    check_dialogue(request, spoken, ignored, names.values())
    if workflow == 'direct' and 'fight' in route(request) and not any('fight' in r['required'] for r in rows):
        raise ValueError('contact in original request has no exchange')
    require(d.setdefault('dur', cursor) == cursor, 'dur differs from shot lengths')
    prefix = request.split(numbered[0])[0] if numbered else request
    for lock in re.finditer(r'(?:一共|总(?:时长|长)|全片|共计|合计|总计|时长|total(?: duration)?)\s*[为是:：]?\s*(\d+(?:\.\d+)?)\s*(?:秒|s\b)', prefix, re.I):
        require(cursor == float(lock[1]), 'changed requested total duration')
    for lock in re.finditer(r'(?<!\d)(\d{1,2})[:：](\d{1,2})(?!\d)', prefix):
        aspect = ':'.join(lock.groups())
        if aspect in ('16:9', '9:16', '4:3', '3:4', '1:1', '21:9'):
            require(d['aspect'] == aspect, 'changed aspect ratio')
    peaks = [i + 1 for i, b in enumerate(beats) if b.get('peak')]
    require(len(peaks) <= 1 and (peaks or not d.get('drama', bool(people))), 'mark one story turn, or set drama:false')
    end_at = sec(d.get('end_at', cursor), 'end_at')
    require(rows[-1]['start'] <= end_at <= cursor, 'end_at outside the last shot')
    for i, g in enumerate(groups):
        g['before'] = round(g['at'] - (groups[i-1]['until'] if i else 0), 4)
        g['after'] = round((groups[i+1]['at'] if i+1 < len(groups) else cursor) - g['until'], 4)
    return d, rows, opened, dict(duration=cursor, peak=peaks, ending_at=end_at,
                                 hold=round(cursor - end_at, 4), dialogue_groups=groups)


def verify(root, sc, doc, rows):
    bundle = root / 'out'
    def read(suffix):
        return (bundle / (doc['id'] + '.' + suffix)).read_text(encoding='utf-8')
    settings = json.loads(read('settings.json'))
    resolved = json.loads(read('resolved.json'))
    prompt = read('prompt.txt')
    blocks = dict(sc.blocks)
    opts = doc.get('delivery', {})
    require(sc.text == prompt == json.loads(read('payload.json'))['prompt'], 'prompt/payload mismatch')
    require(sc.mode == settings['mode'] == resolved['mode'] == 'scene' and sc.writer_info and
            {'SHOTS', 'CLOSE', 'PICTURES'} <= blocks.keys() and not sc.writer_info['level'], 'missing full native writer output')
    require(settings['shots'] == len(resolved['shots']) == len(rows) and
            settings['duration'] == resolved['dur'] == doc['dur'] and
            settings['cuts'] == [r['end'] for r in rows[:-1]] and settings['aspect'] == doc['aspect'],
            'duration, shot count, aspect or cut drift')
    require(set(TAG.findall(prompt)) == set(settings['references']) == set(doc['elements']), 'reference tags changed or unbound')
    for word in opts.get('keep', []):
        require(word in prompt, 'locked phrase changed: ' + word)
    if doc.get('style_prefix'):
        require(blocks.get('STYLE') == doc['style_prefix'], 'style_prefix missing or changed')
    if not opts.get('omit_story'):
        require(blocks.get('STORY') and (not opts.get('story_verbatim') or blocks['STORY'] == opts['story_verbatim']), 'missing or changed story')
    require(not any(c[1] in ('F-WRITER', 'F-FORM') and 'centre' not in c[2] for c in sc.checks), 'writer block check failed')
    shots = blocks['SHOTS'].splitlines()[1:]
    require(len(shots) == len(rows), 'printed shot count changed')
    acts = doc.get('acting', {}).get('beats', [{} for _ in rows])
    quoted = []
    for row, b, ab, shot, line in zip(rows, doc['beats'], acts, resolved['shots'], shots):
        name = 'shot %d ' % row['n']
        require((shot['n'], shot['ts'], shot['te']) == (row['n'], row['start'], row['end']), name + 'cut drift')
        require(line.startswith('镜头%d（%s–%s秒）' % (row['n'], stamp(row['start']), stamp(row['end']))), name + 'printed time drift')
        require(shot['size'] == b['force']['size'], name + 'forced size changed')
        require(not b['force'].get('angle') or b['force']['angle'] == shot['angle'], name + 'forced angle changed')
        if 'light' in b:
            # Verify survival in this particular shot after writer and grammar passes.
            illumination = b['light']
            for tag in sorted(doc.get('people', {}), key=len, reverse=True):
                illumination = re.sub(re.escape(tag) + r'(?![A-Za-z0-9_-])', lambda _: sc.label(tag), illumination)
            require(compact(line).count(compact(illumination)) == 1,
                    name + 'light missing, repeated or changed in SHOTS')
            row['light'] = b['light']
        for k in ('face', 'sfx'):
            if ab.get(k):
                phrase = pair(ab[k], k)
                for tag, person in doc.get('people', {}).items():
                    if tag not in doc.get('elements', []):
                        phrase = phrase.replace(tag, person['name'])
                if compact(phrase) not in compact(line):
                    row.setdefault('review', []).append(k + ' wording changed, check visibility or repetition')
        if b.get('who'):
            require(shot['who'] == b['who'], name + 'subject changed')
        authored = ab.get('say', [])
        if isinstance(authored, dict):
            authored = [authored]
        require(len(authored) == len(shot['lines']), name + 'line count changed')
        for orig, got in zip(authored, shot['lines']):
            require((orig['who'], orig['line'], orig['t'], orig['until'], bool(orig.get('vo'))) ==
                    (got['who'], got['words'], got['a'], got['b'], got['vo']), name + 'changed speech')
            quoted.append(orig['line'])
            if orig.get('listen'):
                at, response = orig['listen']
                require(stamp(at) + '秒' in line and compact(response) in compact(line), name + 'listener cue changed: ' + response)
        row['lines'] = shot['lines']
        row['in_frame'] = shot.get('in_frame', {})
    for word in set(quoted):
        require(blocks.get('LINES', '').count('{' + word + '}') == prompt.count('{' + word + '}') == quoted.count(word),
                'dialogue must appear exactly once per utterance')
        for pair_ in ('“”', '「」', '""', '『』'):
            require(pair_[0] + word + pair_[1] not in blocks['SHOTS'], 'do not re-quote speech in the shot')
    require(bool(quoted) == ('LINES' in blocks), 'unexpected dialogue block')
    calls = []
    for k in ('acting', 'fight'):
        built = sc.spec.get('_quick_form_a' if k == 'acting' else '_quick_fight')
        indices = [r['n'] for r in rows if k in r['required']]
        if built is None:
            require(not indices, k + ' was skipped')
            continue
        require(len(built['beats']) == len(rows), k + ' changed beat count')
        for n in indices:
            if k == 'fight':
                require(built['beats'][n-1].get('do') == sc.spec['beats'][n-1]['do'], 'contact missing from engine input')
            rows[n-1]['executed'].append(k)
        target = root / (k + '.result.json')
        dump(target, built)
        path = SKILLS / ('cinedance-' + k) / 'scripts' / (k + '_build.py')
        calls.append(dict(skill='cinedance-' + k, shots=indices, builder=str(path.relative_to(SKILLS.parent)),
                          builder_sha256=digest(path), result_sha256=digest(target)))
    require(all(r['required'] == r['executed'] for r in rows), 'missing specialist result')
    return prompt, dict(calls=calls, engine=settings['engine'], mode='scene', writer='v2',
                        blocks=resolved['blocks'], writer_info=sc.writer_info, checks=settings['checks'],
                        reference_order=settings['references'], asset_suggestions=settings['assets_needed'])


def stamp(x):
    return ('%.4f' % x).rstrip('0').rstrip('.')


def compact(s):
    return re.sub(r'[\s，,。.!！?？]', '', s)


def run(request, original, out, workflow='auto', project=None, *, originals=None):
    start = time.perf_counter()
    out = Path(out)
    require(not out.exists() and not out.is_symlink(), 'pick a new output directory')
    if workflow == 'auto' and any(isinstance(b, dict) and b.get('source') for b in original.get('beats') or []):
        workflow = 'compiler'
    workflow = plan(request, workflow)['workflow']
    sys.path.insert(0, str(SCENE))
    import asset_registry as registry
    destination = registry.locate(out.parent)
    if project and destination:
        require(project.root == destination.root, 'cannot write Quick into a different project')
    project = project or destination
    registered = ()
    originals = dict(originals or {})
    if project:
        original, registered = project.quick(original)
        for field in ('style', 'style_prefix'):
            originals['bible.json#' + field] = registry.zh(project.bible.get(field))
    doc, rows, opened, timing = prepare(request, original, workflow, registered, originals=originals)
    import g40
    require(Path(g40.__file__).resolve() == SCENE / 'g40.py' and
            Path(g40.WR.__file__).resolve() == SCENE / 'writer.py', 'unexpected engine source')
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        root = Path(tmp) / 'result'
        root.mkdir()
        spec = root / 'spec.json'
        dump(spec, doc)
        (root / 'request.txt').write_text(request, encoding='utf-8')
        data, err = g40.read_spec(str(spec))
        require(not err, err)
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            sc = g40.build_one(data, str(root), out=str(root / 'out'), fresh=True, project=project)
        require(not sc.lint_errors and sc.wrote, 'native build stopped: ' + str(sc.lint_errors[:3]))
        prompt, info = verify(root, sc, doc, rows)
        used = sc.quick_story_fields
        supplied = opened['supplied'] + (['direction'] if doc.get('direction') else [])
        supplied += ['acting.' + p for p in doc.get('acting', {}).get('people', {})]
        opened.update(used=used, treatment=[k for k in opened['supplied'] if k in used],
                      skipped=[k for k in supplied if k not in used],
                      light=sc.quick_light_block, suppressed=sc.quick_story_suppressed)
        for tag in opened['voice_only']:
            require(all(row['in_frame'].get(tag, 'out') == 'out' for row in rows),
                    tag + ' voice_only was placed in frame')
        info['checks'].extend(field_checks(doc))
        if opened['story'] == 'authored':
            for field in opened['skipped']:
                info['checks'].append('CD-UNUSED ' + field + ' not composed into STORY')
        (root / 'prompt.txt').write_text(prompt, encoding='utf-8')
        files = {str(p.relative_to(root)): digest(p) for p in sorted(root.rglob('*')) if p.is_file()}
        # Imported modules may have come through an alias of this directory
        # (e.g. /var and /private/var). Compare actual locations consistently.
        loaded = set()
        for mod in list(sys.modules.values()):
            src = getattr(mod, '__file__', None)
            if isinstance(src, str) and src.endswith('.py'):
                path = Path(src).resolve()
                if SKILLS in path.parents:
                    loaded.add(path)
        loaded.update(SKILLS.parent / c['builder'] for c in info['calls'])
        loaded.update((Path(__file__).resolve(), Path(__file__).with_name('quick.py').resolve()))
        code = {str(p.relative_to(SKILLS.parent)): digest(p) for p in sorted(loaded) if p.suffix == '.py' and p.is_file()}
        receipt = dict(version=json.loads((SKILLS.parent / 'plugin.json').read_text())['version'], build=BUILD,
                       workflow=workflow, draft_format='scene', shots=rows, timing=timing, opening=opened,
                       code=code, files=files, engine_ms=round(sc.elapsed * 1000, 3),
                       local_ms=round((time.perf_counter()-start)*1000, 3), **info)
        if sc.asset_snapshot is not None:
            receipt['asset_snapshot'] = sc.asset_snapshot
        dump(root / 'receipt.json', receipt)
        root.rename(out)
    return receipt
