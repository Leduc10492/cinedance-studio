#!/usr/bin/env python3
"""CineDance project assets. Local files only. No credentials or platform calls."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import uuid


class AssetError(ValueError):
    """A user-correctable asset or project mismatch."""


def check(ok, message):
    if not ok:
        raise AssetError(message)


def read(path):
    def unique(pairs):
        data = {}
        for k, v in pairs:
            check(k not in data, 'duplicate key: ' + k)
            data[k] = v
        return data
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'), object_pairs_hook=unique)
    except (OSError, ValueError) as e:
        raise AssetError('%s: %s' % (path, e)) from e


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode()


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def atomic(path, data):
    check(not path.is_symlink(), 'refuse linked output: ' + str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        tmp = Path(temp.name)
        try:
            temp.write(data)
            temp.flush()
            os.fsync(temp.fileno())
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def token(value, label):
    check(isinstance(value, str) and re.fullmatch(r'[\w.-]+', value)
          and value not in ('.', '..'), 'invalid ' + label)
    return value


def check_tag(tag):
    check(isinstance(tag, str) and re.fullmatch(r'@[\w-]+', tag), 'invalid asset tag: %s' % tag)
    return tag


def version_number(version):
    check(isinstance(version, str) and re.fullmatch(r'v[1-9]\d*', version),
          'expected v1, v2, ... for version')
    return int(version[1:])


PREFIX = {'character': 'char', 'environment': 'loc', 'prop': 'prop'}
START = '<!-- CineDance assets: start -->'
END = '<!-- CineDance assets: end -->'


def filename(tag, category, version, suffix):
    check_tag(tag)
    version_number(version)
    check(category in PREFIX, 'category must be character, environment or prop')
    suffix = suffix.lower()
    video = suffix in {'.mov', '.mp4', '.webm', '.m4v'}
    check(video or suffix in {'.jpg', '.jpeg', '.png', '.webp', '.avif', '.heic', '.tif', '.tiff'},
          'unsupported reference format: ' + suffix)
    # Legacy handles stay verbatim. Strip packing metadata only from the new local filename.
    slug = re.sub(r'^(char|loc|prop)_', '', tag[1:])
    slug = re.sub(r'(_image|_video)?_v\d+$', '', slug)
    medium = ('_video' if video else '_image') if category == 'character' else ''
    return 'refs/%s_%s%s_%s%s' % (PREFIX[category], slug, medium, version, suffix)


def zh(value):
    if isinstance(value, dict):
        return value.get('zh') or value.get('en')
    return value


def owner_field(owner):
    parts = owner.split('.')
    valid = {'people': ('costumes', 'states'), 'places': ('cards',), 'things': ()}
    check(parts[0] in valid and (len(parts) == 2 or
          (len(parts) == 4 and parts[2] in valid[parts[0]])) and all(parts),
          'use people.@id, people.@id.costumes.look, places.key or things.key')
    return 'card' if parts[0] == 'places' else 'sheet'


def owners(bible):
    """One picture may also describe several props. Only inspect semantic slots."""
    result = {}
    for group, nested in [('people', ('states', 'costumes')), ('places', ('cards',)), ('things', ())]:
        for key, record in (bible.get(group) or {}).items():
            if not isinstance(record, dict):
                continue
            path = group + '.' + key
            rows = [(path, record)]
            for sub in nested:
                rows.extend((path + '.' + sub + '.' + k, v) for k, v in (record.get(sub) or {}).items())
            for owner, item in rows:
                if isinstance(item, dict) and item.get(owner_field(owner)):
                    result[owner] = item[owner_field(owner)]
    return result


def locate(start, required=False):
    """Resolve from the input, never from an account's last-open project."""
    if not start:
        return None
    root = Path(start).resolve()
    for p in (root, *root.parents):
        assets = p / 'assets.json'
        if assets.is_file():
            check(not assets.is_symlink(), 'refuse linked assets.json')
            records = read(assets)
            if isinstance(records, dict) and '_project' in records:
                return Project(p, records)
            break
        if (p / 'bible.json').exists() or (p / '00-project.md').exists() or (p / '.git').exists():
            break
    check(not required, 'no managed project here: %s (initialize the correct folder first)' % start)
    return None


class Project:
    def __init__(self, root, records, bible=None):
        self.root = Path(root).resolve()
        self.records = records
        self.meta = records['_project']
        check(isinstance(self.meta, dict) and self.meta.get('id'), 'missing project id')
        self.bible = read(self.path('bible.json')) if bible is None else bible
        check(isinstance(self.bible, dict), 'invalid bible.json')
        self.links = owners(self.bible)

    def path(self, relative):
        check(isinstance(relative, str) and relative and not Path(relative).is_absolute(),
              'expected a project-relative file')
        p = self.root / relative
        check('..' not in Path(relative).parts and p.resolve().is_relative_to(self.root)
              and not p.is_symlink(), 'unsafe project path: ' + relative)
        return p

    def active(self, tag):
        item = self.records.get(tag, {})
        return item if item.get('status') == 'approved' else {}

    def lookup(self, queries=()):
        rows = []
        for tag in dict.fromkeys([*self.links.values(), *self.records]):
            if tag == '_project':
                continue
            rec = self.records.get(tag, {})
            paths = [p for p, t in self.links.items() if t == tag]
            names = [self.bible[p.split('.')[0]][p.split('.')[1]].get('name', '') for p in paths]
            search = ' '.join(map(str, [tag, rec.get('display_name'), *names, *paths]))
            if queries and not any(q == tag if q.startswith('@') else q in search for q in queries):
                continue
            rows.append(dict(tag=tag, owners=paths, status=rec.get('status', 'unbound'),
                             **{k: v for k, v in rec.items() if k not in ('status', 'history')}))
        descriptions = {key: {k: zh(item[k]) for k in ('name', 'kind', 'anchor', 'design') if k in item}
                        for key, item in self.bible.get('people', {}).items()
                        if not item.get('sheet') and any(
                            q == key or q in str(item.get('name', '')) for q in queries)}
        return dict(project=self.meta, assets=rows, text_only=descriptions)

    def snapshot(self, tags):
        rows = {}
        for tag in dict.fromkeys(tags):
            item = self.active(tag)
            row = {k: v for k, v in item.items() if k not in ('history', 'candidate')}
            if row.get('file'):
                path = self.path(row['file'])
                check(path.is_file() and digest(path) == row.get('sha256'),
                      tag + ': missing or changed source file, register a new approved version')
            row['owners'] = sorted(p for p, t in self.links.items() if t == tag)
            rows[tag] = row if item else dict(status='unbound', owners=row['owners'])
        return dict(project=self.meta, bindings=rows)

    def verify(self, snapshot, tags):
        check(isinstance(snapshot, dict) and list(snapshot.get('bindings', {})) == list(tags)
              and snapshot == self.snapshot(tags), 'project or asset binding changed: rebuild this clip')

    def selected_sheet(self, doc, key):
        for mode, group in (('state', 'states'), ('costume', 'costumes')):
            look = (doc.get(mode) or {}).get(key)
            tag = self.links.get('people.%s.%s.%s' % (key, group, look)) if look else None
            if tag:
                return tag

    def validate_cast(self, doc):
        for path, tag in owners(doc).items():
            expected = self.links.get(path)
            if doc.get('quick') and path.startswith('people.') and path.count('.') == 1:
                expected = self.selected_sheet(doc, path.split('.')[1]) or expected
            if expected:
                check(tag == expected, 'conflicting project binding: ' + path)
            elif path.startswith('people.'):
                check(not any(p.startswith('people.') and t == tag for p, t in self.links.items()),
                      'already assigned to a different character or look: ' + tag)
        for key, person in doc.get('people', {}).items():
            saved = self.bible.get('people', {}).get(key, {})
            if saved.get('name') and person.get('name'):
                check(zh(saved['name']) == zh(person['name']), 'conflicting project character: ' + key)

    def quick(self, original):
        """Resolve the selected cast, state, objects and place into one standalone input."""
        doc = copy.deepcopy(original)
        self.validate_cast(doc)
        tags = []
        def use(item, field):
            tag = item.get(field)
            if tag:
                check(self.active(tag), 'not an approved project asset: ' + tag)
                tags.append(tag)
        if 'style_prefix' not in doc and not doc.get('delivery', {}).get('omit_style'):
            for field in ('style_prefix', 'style'):
                style = zh(self.bible.get(field))
                if isinstance(style, str) and style.strip():
                    doc['style_prefix'] = style
                    doc.setdefault('delivery', {}).setdefault('style_source', 'bible.json#' + field)
                    break
        people = doc.setdefault('people', {})
        cast = doc.get('cast', list(people))
        others = [*doc.get('extras', []), *(f['who'] for f in doc.get('far', []) if f.get('who'))]
        for key in dict.fromkeys([*cast, *others]):
            person = copy.deepcopy(self.bible.get('people', {}).get(key, {}))
            person.update(people.get(key, {}))
            check(person, 'unknown project character: ' + key)
            for name, group in [('state', 'states'), ('costume', 'costumes')]:
                selected = (doc.get(name) or {}).get(key)
                options = person.pop(group, {})
                if selected:
                    check(selected in options, 'unknown %s: %s %s' % (name, key, selected))
                    variant = options[selected]
                    person[group] = {selected: variant}
                    if name == 'costume' and variant.get('text'):
                        person['costume'] = variant['text']
            selected_sheet = self.selected_sheet(doc, key)
            if selected_sheet:
                person['sheet'] = selected_sheet
            if 'name' in person:
                person['name'] = zh(person['name'])
            if not person.get('sheet') and not person.get('design') and person.get('anchor'):
                person['design'] = zh(person['anchor'])
            people[key] = person
            use(person, 'sheet')
        place = doc.get('place')
        if isinstance(place, str):
            check(place in self.bible.get('places', {}), 'unknown project location: ' + place)
            place = copy.deepcopy(self.bible['places'][place])
            cards = place.pop('cards', {})
            state = doc.get('place_state') or doc.get('hour')
            check(not doc.get('place_state') or state in cards, 'unknown place state')
            if state in cards:
                place.update(cards[state])
            for k in ('name', 'map'):
                if k in place:
                    place[k] = zh(place[k])
            doc['place'] = place
        if isinstance(place, dict):
            use(place, 'card')
        things = doc.setdefault('things', {})
        wanted = [*things, *doc.get('props', {}), *(b.get('thing') for b in doc.get('beats', []))]
        for key in dict.fromkeys(k for k in wanted if isinstance(k, str)):
            item = copy.deepcopy(self.bible.get('things', {}).get(key, {}))
            item.update(things.get(key, {}))
            if item:
                if 'name' in item:
                    item['name'] = zh(item['name'])
                things[key] = item
                use(item, 'sheet')
        for ref in doc.get('refs', []):
            use(ref, 'tag')
        return doc, list(dict.fromkeys(tags))

    def bind_text(self, doc, tags, text, blocks):
        """Resolve cast keys only at the prompt boundary. Keep blocking and acting keyed by role."""
        aliases = {}
        keys = [*doc.get('cast', []), *doc.get('extras', []),
                *(f['who'] for f in doc.get('far', []) if f.get('who'))]
        for key in keys:
            if not key.startswith('@') or key in tags:
                continue
            tag = self.selected_sheet(doc, key) or self.links.get('people.' + key)
            person = self.bible.get('people', {}).get(key, {})
            if tag and tag in tags and self.active(tag):
                aliases[key] = tag
            elif not tag and person.get('name') and (person.get('design') or person.get('anchor')):
                aliases[key] = zh(person['name'])
        if not aliases:
            return text, blocks
        pattern = re.compile(r'(?<![A-Za-z0-9_.])@[\w-]+', re.ASCII)
        descriptors = {name for name in aliases.values() if not name.startswith('@') and '的' in name}
        def swap(value):
            result = pattern.sub(lambda m: aliases.get(m[0], m[0]), value)
            for name in descriptors:
                # The source may already place the role's defining attribute immediately before its key.
                prefix = name.rpartition('的')[0] + '的'
                result = re.sub(re.escape(prefix) + r'[ \t]*' + re.escape(name), lambda m: name, result)
            return result
        # Never turn an exact quoted line or an approved style into a different string.
        locked = (doc.get('delivery') or {}).get('keep', [])
        quoted = re.findall(r'“[^”]+”|\{[^{}]+\}', text)
        for phrase in [*locked, *quoted, dict(blocks).get('STYLE', '')]:
            check(swap(phrase) == phrase, 'a literal phrase contains a conflicting role tag')
        return swap(text), [(key, swap(body)) for key, body in blocks]

    def register(self, change, copies):
        """Record a confirmed local picture or keep an unselected candidate aside."""
        allowed = {'tag', 'category', 'display_name', 'status', 'source', 'file', 'version',
                   'expected_version', 'owner', 'media', 'kind', 'source_type', 'source_id'}
        check(isinstance(change, dict) and not set(change) - allowed, 'unknown registration field')
        owner = change.get('owner')
        proposed = None
        if owner:
            owner_field(owner)
            bits = owner.split('.')
            proposed = self.links.get(owner) or '@' + '_'.join(bits[1::2]).lstrip('@')
        tag = check_tag(change.get('tag') or proposed)
        check(not any(k != tag and k.casefold() == tag.casefold() for k in self.records),
              'duplicate asset handle: ' + tag)
        old = self.active(tag)
        inferred = {'people': 'character', 'places': 'environment', 'things': 'prop'}
        category = change.get('category') or old.get('category') or (inferred[bits[0]] if owner else None)
        check(category in PREFIX and (not old or category == old['category']), 'missing or changed category')
        for path, used in self.links.items():
            if used == tag and not path.startswith('things.'):
                required = 'character' if path.startswith('people.') else 'environment'
                check(required == category, 'wrong category for ' + path)
        status = change.get('status', 'pending')
        check(status in ('pending', 'approved'), 'expected pending or approved')
        old_n = version_number(old['version']) if old else 0
        ver = change.get('version', 'v%d' % (old_n + 1))
        n = version_number(ver)
        item = dict(category=category, display_name=change.get('display_name') or old.get('display_name') or tag[1:],
                    status=status, version=ver)
        check('source' not in change or 'file' not in change, 'choose source or file')
        if 'source' in change or 'file' in change:
            src = self.path(change.get('source', change.get('file')))
            check(src.is_file() and src.stat().st_size, 'missing or empty file: ' + str(src))
            dest = src
            if 'source' in change and status == 'approved':
                dest = self.path(filename(tag, category, ver, src.suffix))
                check(dest not in copies or copies[dest] == src, 'conflicting reference filenames')
                if dest.exists():
                    check(dest.is_file() and digest(src) == digest(dest), 'refuse to overwrite ' + str(dest))
                else:
                    copies[dest] = src
            item.update(file=str(dest.relative_to(self.root)), sha256=digest(src))
        if change.get('media'):
            kind = change.get('kind', 'image')
            check(kind in ('image', 'video'), 'unknown media kind')
            item.update(media=token(change['media'], 'media ID'), kind=kind)
        if 'source_id' in change:
            check(change.get('source_type') in ('media_input', 'image_job', 'video_input'), 'source_type required')
            item.update(source_id=token(change['source_id'], 'source ID'), source_type=change['source_type'])
        check(any(item.get(k) for k in ('file', 'source_id', 'media')), 'a real source is required')
        if status != 'approved':
            if old:
                old['candidate'] = item
            else:
                self.records[tag] = item
            return
        if old:
            check(change.get('expected_version') == old['version'], tag + ': check expected_version before updating')
            if n == old_n and not old.get('file') and item.get('file'):
                check('file' in change and not any(k in change for k in ('source_id', 'media', 'owner')),
                      'only a verified local copy of the existing version can be linked')
                old.update(file=item['file'], sha256=item['sha256'])
                return
            check(n == old_n + 1, 'use the next version for ' + tag)
            self.snapshot([tag])
            same_file = item.get('sha256') and item['sha256'] == old.get('sha256')
            same_input = ({item.get('source_id'), item.get('media')} &
                          {old.get('source_id'), old.get('media')}) - {None}
            check(not same_file and not same_input, 'source already registered: reuse ' + tag)
            item['history'] = old.get('history', []) + [
                {k: v for k, v in old.items() if k not in ('history', 'candidate')}]
        if owner:
            field = owner_field(owner)
            check(bits[0] == 'things' or category == ('character' if bits[0] == 'people' else 'environment'),
                  'asset category does not match owner')
            node = self.bible
            for key in bits:
                check(isinstance(node.get(key), dict), 'unknown Bible record: ' + owner)
                node = node[key]
            check(not node.get(field) or node[field] == tag, 'keep the existing handle for ' + owner)
            if bits[0] == 'people':
                check(not any(p.startswith('people.') and p != owner and t == tag
                              for p, t in self.links.items()), 'different role already owns ' + tag)
            node[field] = tag
            self.links[owner] = tag
        self.records[tag] = item

    def scope(self):
        root = token(self.meta.get('higgsfield_root_id'), 'Higgsfield project_root_id')
        return dict(kind='project', project_root_id=root)

    @staticmethod
    def previous(item, key):
        return next((row[key] for row in [item] + list(reversed(item.get('history', []))) if row.get(key)), None)

    def hf_plan(self, tag, library, handle=None):
        """Produce connector arguments, never call the connector. A full scoped lookup comes first."""
        scope = self.scope()
        item = self.active(tag)
        check(item, 'not approved: ' + tag)
        self.snapshot([tag])
        check(library.get('scope') == scope and library.get('has_more') is False
              and isinstance(library.get('items'), list) and not library.get('error'),
              'need a complete search of this project library')
        name = self.previous(item, 'higgsfield_name') or tag[1:]
        ident = self.previous(item, 'asset')
        source = item.get('source_id') or item.get('media')
        matches = [x for x in library['items'] if (x.get('name') or '').casefold() == name.casefold()
                   or x.get('display_name') == item.get('display_name', tag[1:])
                   or (ident and x.get('id') == ident)
                   or (source and any(m.get('id') == source for m in (x.get('medias') or x.get('video_medias') or [])))]
        if matches or ident:
            check(len(matches) == 1 and (not ident or matches[0].get('id') == ident)
                  and matches[0].get('category') == item['category'],
                  'missing, ambiguous or conflicting Element: ' + tag)
            return dict(operation='elements_get', args=dict(scope=scope, element_ids=[token(matches[0]['id'], 'Element ID')]))
        check(not item.get('conflict'), 'resolve drift before creation')
        kind = item.get('source_type') or ('video_input' if item.get('kind') == 'video' else 'media_input')
        check(source, 'upload/confirm a source first')
        check(not self.meta.get('offline'), 'offline project: no Element creation')
        args = dict(scope=scope, category=item['category'], display_name=item['display_name'], version=item['version'])
        if handle:
            check(handle in (tag, tag[1:]), 'handle does not match approved tag')
            args['name'] = handle
        args['video_medias' if kind == 'video_input' else 'medias'] = [dict(id=source, type=kind)]
        return dict(operation='elements_create', args=args)

    def sync(self, reply, local_tag=None):
        """Apply a scoped read-back. Refuse to promote new looks or move a cross-project ID."""
        conflicts = {}
        check(reply.get('platform', 'higgsfield') in ('libtv', 'higgsfield', 'upload'), 'unknown platform')
        if reply.get('platform') == 'upload':
            tag = check_tag(reply.get('tag'))
            item = self.active(tag)
            self.snapshot([tag])
            check(item and item.get('sha256') and item['sha256'] == reply.get('sha256')
                  and item['version'] == reply.get('version') and not reply.get('error'),
                  'confirm the upload of this exact file and version')
            check(not item.get('asset') and not item.get('source_id') and reply.get('kind') in ('image', 'video'),
                  'upload must not replace an Element binding')
            media = token(reply.get('media'), 'media ID')
            check(item.get('media', media) == media, 'upload already bound')
            item.update(media=media, kind=reply['kind'])
            return {}
        lib = reply.get('platform') == 'libtv'
        if lib:
            project = token(self.meta.get('libtv_project_id'), 'LibTV project ID')
            check(reply.get('project_id') == project, 'wrong LibTV project')
        else:
            check(reply.get('scope') == self.scope(), 'wrong Elements library')
        check(isinstance(reply.get('items'), list) and not reply.get('error'), 'missing read-back items')
        check(not local_tag or (not lib and len(reply['items']) == 1), 'use --tag with one returned Element')
        seen = set()
        for row in reply['items']:
            if lib:
                tag = check_tag(row.get('tag'))
            else:
                name = token(row.get('name'), 'Element handle')
                tag = check_tag(local_tag or next((t for t, r in self.records.items()
                                  if r.get('higgsfield_name') == name), '@' + name))
            item = self.active(tag)
            check(item and tag not in seen, 'unknown or duplicate project asset: ' + tag)
            seen.add(tag)
            self.snapshot([tag])
            if lib:
                check(row.get('version') == item['version'] and row.get('project_id', project) == project
                      and item.get('libtv_project_id', project) == project,
                      tag + ': wrong LibTV version or project')
                link = {k: token(row[k], k) for k in ('node_id', 'asset_id') if row.get(k)}
                old = item.get('libtv', {})
                check(link and all(old.get(k, v) == v for k, v in link.items()), 'unknown or different LibTV binding')
                link = {**old, **link}
                check(not any(any(v == r.get('libtv', {}).get(k) for k, v in link.items())
                              for t, r in self.records.items() if t != tag), 'LibTV binding already in use')
                item['libtv'] = link
                item['libtv_project_id'] = project
                continue
            ident = token(row.get('id'), 'Element ID')
            media = (row.get('video_medias') if item.get('source_type') == 'video_input' or item.get('kind') == 'video'
                     else row.get('medias')) or []
            main = media[0].get('id') if media else None
            expected = item.get('source_id') or item.get('media')
            prior_id = self.previous(item, 'asset')
            if (row.get('version') != item.get('version') or row.get('category') != item.get('category')
                    or row.get('status') != 'completed' or not main
                    or (prior_id and prior_id != ident) or (item.get('higgsfield_name', name) != name)
                    or (item.get('higgsfield_root_id', self.meta['higgsfield_root_id']) != self.meta['higgsfield_root_id'])
                    or (expected and expected != main) or not (expected or item.get('asset'))):
                item['conflict'] = dict(id=ident, version=row.get('version'), source_id=main, status=row.get('status'))
                conflicts[tag] = item['conflict']
                continue
            check(not any(k != tag and (r.get('asset') == ident or
                          r.get('higgsfield_name', k[1:]).casefold() == name.casefold())
                          for k, r in self.records.items() if k != '_project'),
                  'Element ID or name already registered under a different tag')
            item.update(asset=ident, source_id=token(main, 'source ID'), source_type=media[0].get('type'),
                        higgsfield_name=name, higgsfield_root_id=self.meta['higgsfield_root_id'])
            for k in ('media', 'kind', 'conflict'):
                item.pop(k, None)
        return conflicts

    def libtv_refs(self, settings):
        """Return ordered node selections, never submit a job or change the project."""
        project = token(self.meta.get('libtv_project_id'), 'LibTV project ID')
        tags = settings.get('references', [])
        self.verify(settings.get('asset_snapshot'), tags)
        nodes = {}
        for tag in tags:
            item = self.active(tag)
            link = item.get('libtv', {})
            check(item.get('libtv_project_id') == project and link.get('node_id'),
                  'verify the LibTV project and node for ' + tag)
            nodes[tag] = link['node_id']
        return dict(project_id=project, nodes=nodes, offline=bool(self.meta.get('offline')))

    def save(self, copies):
        md = self.path('00-project.md')
        body = md.read_text(encoding='utf-8') if md.exists() else ''
        check(body.count(START) == body.count(END) <= 1 and body.find(START) <= body.find(END),
              'damaged asset summary markers')
        rows = [START, '## 项目资产（自动生成）', '',
                '| 标签 | 名称 | 版本 | 状态 | 文件 |', '|---|---|---|---|---|']
        for tag, item in self.records.items():
            if tag == '_project':
                continue
            state = '本地已选，平台待核对' if item.get('conflict') else item.get('status', 'unbound')
            if item.get('candidate'):
                state += '（有候选）'
            fields = [tag, item.get('display_name'), item.get('version'), state, item.get('file')]
            rows.append('| ' + ' | '.join(str(v or '—').replace('|', r'\|').replace('\n', ' ') for v in fields) + ' |')
        table = '\n'.join(rows + [END])
        if START in body:
            body = body[:body.index(START)] + table + body[body.index(END) + len(END):]
        else:
            body += ('\n\n' if body else '') + table + '\n'
        files = {self.path('assets.json'): encode(self.records), md: body.encode()}
        bible = self.path('bible.json')
        if not bible.exists() or self.bible != read(bible):
            files[bible] = encode(self.bible)
        prior = {p: p.read_bytes() if p.exists() else None for p in files}
        written = []
        try:
            hashes = {r['file']: r['sha256'] for r in self.records.values() if r.get('file')}
            for dest, source in copies.items():
                check(not dest.exists(), 'target exists: ' + str(dest))
                data = source.read_bytes()
                check(hashlib.sha256(data).hexdigest() == hashes.get(str(dest.relative_to(self.root))),
                      'source changed while registering')
                atomic(dest, data)
                written.append(dest)
            for p, data in files.items():
                if prior[p] != data:
                    atomic(p, data)
                    written.append(p)
        except BaseException:
            for p in reversed(written):
                if prior.get(p) is None:
                    p.unlink(missing_ok=True)
                else:
                    atomic(p, prior[p])
            raise


def initialize(root, args):
    """One explicit enrolment. Existing unscoped platform IDs need a scoped read-back."""
    path = root / 'assets.json'
    check(not any((root / name).is_symlink() for name in ('assets.json', 'bible.json', '00-project.md')),
          'refuse a linked project registry')
    data = read(path) if path.exists() else {}
    check(isinstance(data, dict) and '_project' not in data, 'project already initialized or invalid')
    bible = read(root / 'bible.json') if (root / 'bible.json').is_file() else {}
    meta = dict(id=uuid.uuid4().hex)
    if args.offline:
        meta['offline'] = True
    project = Project(root, {'_project': meta}, bible)
    legacy = []
    if args.import_elements:
        legacy = read(project.path('elements.json'))
        check(isinstance(legacy, list), 'expected a list in elements.json')
    for row in legacy:
        tag = check_tag('@' + row['name'])
        check(tag not in data, 'duplicate legacy handle: ' + tag)
        version_number(row['version'])
        filename_stem = check_tag(row['tag'])[1:]
        pictures = [p for p in (root / 'refs').glob(filename_stem + '.*')
                    if p.suffix.lower() in ('.png', '.webp', '.jpeg', '.jpg', '.mov', '.mp4')]
        check(len(pictures) <= 1, 'ambiguous legacy source for ' + tag)
        data[tag] = dict(asset=token(row['element_id'], 'Element ID'), category=row['category'],
                         version=row['version'], display_name=row.get('display_name') or row['name'],
                         status='approved')
        if pictures:
            data[tag]['file'] = str(pictures[0].relative_to(root))
    for tag, record in data.items():
        check_tag(tag)
        check(isinstance(record, dict), 'invalid legacy asset ' + tag)
        if record.get('asset'):
            record['conflict'] = {'reason': 'verify legacy ID in this project'}
        if record.get('file'):
            previous = record.get('sha256')
            record['sha256'] = digest(project.path(record['file']))
            check(not previous or previous == record['sha256'], 'legacy source changed for ' + tag)
        record.setdefault('status', 'approved' if (record.get('media') or record.get('asset')) else 'pending')
        record.setdefault('version', 'v1')
        version_number(record['version'])
        if not record.get('category'):
            owner = next((p for p, t in project.links.items() if t == tag), '')
            record['category'] = {'people': 'character', 'places': 'environment'}.get(owner.split('.')[0], 'prop')
        project.records[tag] = record
    return project


def default_bible(base):
    project = locate(base)
    return os.path.relpath(project.root / 'bible.json', base) if project else None


def saved_snapshot(out, name):
    path = Path(out) / (name + '.settings.json')
    return read(path).get('asset_snapshot') if path.is_file() else None


def guard_file(out, name, spec):
    path = Path(out) / (name + '.settings.json')
    settings = read(path) if path.is_file() else {}
    project = guard_bundle(settings, spec)
    if project:
        refs = Path(out) / (name + '.refs.txt')
        check(refs.is_file() and ref_order(refs) == settings.get('references'), 'missing or changed reference order')
    return project


def ref_order(path):
    return re.findall(r'^[ \t]*\d+[ \t]+(@\S+)', Path(path).read_text(encoding='utf-8'), flags=re.M)


def guard_bundle(settings, spec_path, assets_path=None):
    """A managed binding is pinned even if the project was later moved or removed."""
    snap = settings.get('asset_snapshot')
    project = locate(Path(spec_path).resolve().parent) if spec_path else None
    if assets_path:
        registry = Path(assets_path).resolve()
        if project:
            check(registry == project.root / 'assets.json', 'wrong project assets.json')
        elif registry.name == 'assets.json':
            project = locate(registry.parent, required=bool(snap))
    if project or snap:
        check(project and snap, 'missing project or asset snapshot: rebuild inside the correct project')
        project.verify(snap, settings.get('references', []))
    return project


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='cmd', required=True)
    for cmd in ('init', 'bind', 'show', 'register', 'sync', 'hf-plan', 'libtv-refs'):
        p = commands.add_parser(cmd)
        p.add_argument('project', type=Path, help='local project directory')
        if cmd in ('init', 'bind'):
            p.add_argument('--higgsfield-root-id')
            p.add_argument('--libtv-project-id')
            if cmd == 'init':
                p.add_argument('--offline', action='store_true', help='disable generation requests for this copy')
                p.add_argument('--import-elements', action='store_true', help='adopt a reviewed legacy elements.json once')
        elif cmd == 'show':
            p.add_argument('query', nargs='*', help='tag, owner or display name')
        elif cmd == 'hf-plan':
            p.add_argument('tag')
            p.add_argument('library', type=Path, help='complete scoped lookup JSON')
            p.add_argument('--handle', help='exact user-specified handle only')
        else:
            p.add_argument('input', type=Path)
            if cmd == 'sync':
                p.add_argument('--tag', help='local binding for one backend-assigned handle')
    args = parser.parse_args(argv)
    root = args.project.resolve()
    if args.cmd == 'show':
        return locate(root, required=True).lookup(args.query)
    if args.cmd == 'libtv-refs':
        return locate(root, required=True).libtv_refs(read(args.input))
    if args.cmd == 'hf-plan':
        return locate(root, required=True).hf_plan(args.tag, read(args.library), args.handle)
    import fcntl
    check(root.is_dir(), 'expected a project directory')
    fd = os.open(root, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        project = initialize(root, args) if args.cmd == 'init' else locate(root, required=True)
        check(root == project.root, 'write from the project root only')
        copies, conflicts = {}, {}
        if args.cmd in ('init', 'bind'):
            for key in ('higgsfield_root_id', 'libtv_project_id'):
                value = getattr(args, key)
                if value:
                    check(project.meta.setdefault(key, token(value, key)) == value, 'refuse to change ' + key)
        if args.cmd == 'register':
            data = read(args.input)
            changes = data if isinstance(data, list) else [data]
            check(len({r.get('tag') or r.get('owner') for r in changes}) == len(changes),
                  'duplicate tag in registration batch')
            for change in changes:
                project.register(change, copies)
        if args.cmd == 'sync':
            conflicts = project.sync(read(args.input), args.tag)
        project.save(copies)
        return dict(command=args.cmd, assets=len(project.records)-1, conflicts=conflicts)
    finally:
        os.close(fd)


if __name__ == '__main__':
    try:
        result = main()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if result.get('conflicts'):
            sys.exit(3)
    except (ValueError, KeyError, TypeError, OSError, AttributeError) as e:
        sys.exit('CineDance assets: ' + str(e))
