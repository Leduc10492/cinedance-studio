#!/usr/bin/env python3
"""The move library: list, show and resolve short codes (standard library only).

    python3 -I scripts/moves.py list                 # every style: prefix, name, count
    python3 -I scripts/moves.py list BOX             # one style's codes (prefix, file stem or style name)
    python3 -I scripts/moves.py show MT-K1           # one move in full
    python3 -I scripts/moves.py resolve "BOX-H1 -> MT-K1" H1 WC-T9   # a chain, in order, aliases resolved
    add --json for machine-readable output; --lib DIR reads another library folder (tests).

Codes: a bare code (H1, K2, T5) is the default style (`bare_prefix` in index.json); every other style
carries its prefix (BOX-H1, MT-K1, WC-H1). A chain is written with arrows ("BOX-H1 → MT-K1"), commas or
spaces; the order is kept, a repeat stays a repeat. Exit 0 = every code resolved; 2 = an unknown code or style.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_LIB = os.path.join(os.path.dirname(HERE), 'references', 'moves')
SPLIT = re.compile(r'\s*(?:→|->|=>|>|,|;|\s)\s*')
FIELDS = ('code', 'name', 'kind', 'move', 'contact', 'reaction')


class Library:
    def __init__(self, folder):
        self.folder = folder
        path = os.path.join(folder, 'index.json')
        if not os.path.isfile(path):
            raise LookupError('no move library at %s (index.json missing)' % folder)
        with open(path, encoding='utf-8') as fh:
            self.index = json.load(fh)
        self.bare = (self.index.get('bare_prefix') or '').upper()
        self.styles = self.index.get('styles') or []
        self.entries, self.order, self.style_of = {}, [], {}
        for st in self.styles:
            with open(os.path.join(folder, st['file']), encoding='utf-8') as fh:
                data = json.load(fh)
            for e in data.get('entries') or []:
                code = e['code']
                if code in self.entries:
                    raise ValueError('duplicate code %s in %s' % (code, st['file']))
                self.entries[code] = e
                self.order.append(code)
                self.style_of[code] = st
        self.aliases = {k.upper(): v for k, v in (self.index.get('aliases') or {}).items()}

    def canon(self, query):
        """the library code for a query (a code, an alias, a bare-prefixed code), or None."""
        q = query.strip().strip('"\'`').upper()
        if not q:
            return None
        if q in self.entries:
            return q
        if q in self.aliases and self.aliases[q] in self.entries:
            return self.aliases[q]
        if self.bare and q.startswith(self.bare + '-') and q[len(self.bare) + 1:] in self.entries:
            return q[len(self.bare) + 1:]
        return None

    def style(self, query):
        q = query.strip().lower()
        for st in self.styles:
            stem = os.path.splitext(st['file'])[0].lower()
            if q in (st['prefix'].lower(), stem, st['style'].lower()):
                return st
        return None


def chain(args):
    out = []
    for a in args:
        out += [x for x in SPLIT.split(a.strip()) if x]
    return out


def text_entry(e, st):
    lines = ['%s · %s · %s · %s' % (e['code'], e.get('name', ''), e.get('kind', ''), st['style'])]
    for k in ('move', 'contact', 'reaction'):
        v = e.get(k)
        if isinstance(v, list):
            v = '; '.join(v)
        if v:
            lines.append('  %s: %s' % (k, v))
    return '\n'.join(lines)


def main(argv):
    as_json = '--json' in argv
    argv = [a for a in argv if a != '--json']
    lib_dir = DEFAULT_LIB
    if '--lib' in argv:
        i = argv.index('--lib')
        lib_dir = argv[i + 1]
        del argv[i:i + 2]
    if not argv or argv[0] not in ('list', 'show', 'resolve'):
        print(__doc__.strip())
        return 2
    try:
        lib = Library(lib_dir)
    except (LookupError, ValueError, OSError, json.JSONDecodeError) as e:
        print('ERROR: %s' % e, file=sys.stderr)
        return 2
    cmd, rest = argv[0], argv[1:]
    if cmd == 'list':
        if not rest:
            rows = [{'prefix': s['prefix'], 'style': s['style'], 'count': s.get('count'), 'file': s['file']} for s in lib.styles]
            if as_json:
                print(json.dumps(rows, ensure_ascii=False, indent=1))
            else:
                for r in rows:
                    print('%-5s %-45s %s' % (r['prefix'], r['style'], r['count']))
                print('%d styles · %d codes' % (len(rows), len(lib.order)))
            return 0
        st = lib.style(' '.join(rest))
        if not st:
            print('ERROR: unknown style "%s"; run "list" for the prefixes' % ' '.join(rest), file=sys.stderr)
            return 2
        codes = [c for c in lib.order if lib.style_of[c] is st]
        if as_json:
            print(json.dumps([lib.entries[c] for c in codes], ensure_ascii=False, indent=1))
        else:
            for c in codes:
                print('%-9s %s' % (c, lib.entries[c].get('name', '')))
        return 0
    queries = rest[:1] if cmd == 'show' else chain(rest)
    if not queries:
        print('ERROR: give a code', file=sys.stderr)
        return 2
    found, missing = [], []
    for q in queries:
        c = lib.canon(q)
        if c is None:
            missing.append(q)
        else:
            found.append((q, c))
    if missing:
        print('ERROR: unknown code%s: %s' % ('s' if len(missing) > 1 else '', ', '.join(missing)), file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps([dict(lib.entries[c], query=q, style=lib.style_of[c]['style']) for q, c in found],
                         ensure_ascii=False, indent=1))
    else:
        if cmd == 'resolve':
            print(' → '.join(c for _, c in found))
        for n, (q, c) in enumerate(found, 1):
            head = '%d. ' % n if cmd == 'resolve' else ''
            print(head + text_entry(lib.entries[c], lib.style_of[c]) + ('' if q.upper() == c else '\n  (from %s)' % q))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
