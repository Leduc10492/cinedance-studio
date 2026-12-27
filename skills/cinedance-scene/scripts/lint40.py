#!/usr/bin/env python3
"""The post-build lint.

    from lint40 import lint, normalise, lint_lib, lint_film
    findings = lint(text, blocks, resolved, lang)   # blocks: [(name, text)] or None; resolved: resolved.json v2 or None
    text2, edits = normalise(text, lang)            # safe grammar fixes (L05); never touches {...}, "..." or the curly-quoted text
    findings = lint_lib(lib)                        # L34: L05, L08 and L26 over every string of a library (lib40.json)
    findings = lint_film(parts)                     # L35: the reference order across the parts of a film

Each finding is {'code', 'severity', 'shot', 'msg', 'hint'}:
- code: 'L01' ... 'L36' (blocking B-* and acting F-* codes come only from hooks);
- severity: 'fix' (the engine re-solves with the hint or normalises, then lints again), 'error' (a hard error; the
  bundle is blocked when it is left after the fix loop) or 'check' (advice, never blocks);
- shot: the 1-based shot number as printed in the prompt ("SHOT k"), i.e. resolved shots[i] with i = shot - 1, or None;
- msg: one sentence naming the field the writer (or the engine) should change;
- hint: a machine-readable fix, e.g. {"exclude_move": "pushed_back", "shot": 3} or {"replace": [a, b], "block": "STYLE"};
  every hint also carries 'rule' (the sub-check) and, when known, 'block' and 'at' (the character offset).

Text-only checks run on any prompt (resolved=None), so any prompt can be linted. Checks that need
resolved.json v2 fields run when the fields exist and are skipped silently otherwise. The module reads only
lib_lint.json (and lib40.json for `python3 lint40.py lib`); it never imports g40.py. Standard library only.

CLI:
    python3 scripts/lint40.py lint PROMPT.txt [--resolved R.json] [--lang zh|en] [--json]
    python3 scripts/lint40.py normalise PROMPT.txt [--lang zh|en] [--out FILE]
    python3 scripts/lint40.py lib [LIB.json]
    python3 scripts/lint40.py corpus NAME=GLOB[|GLOB...] [NAME=GLOB ...] [--tsv OUT] [--samples 3] [--proto COUNTS.tsv]
"""
import bisect
import glob as _glob
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIB_PATH = os.path.join(HERE, 'lib_lint.json')
LIB40_PATH = os.path.join(HERE, 'lib40.json')

_L = None
_RX = {}
_MULTI = {'shot_head', 'block_head', 'sub_head', 'row_head', 'ledger_row', 'first_frame', 'ref_place', 'ref_person',
          'ref_group', 'ref_tag_line', 'L03_blank'}
HAN = re.compile(r'[㐀-鿿]')
PARA = re.compile(r'[^\n]*\S[^\n]*(?:\n[^\n]*\S[^\n]*)*')
CYR = re.compile('[%s-%s]' % (chr(0x400), chr(0x4ff)))
SEV_ORDER = {'error': 0, 'fix': 1, 'check': 2}


def lib():
    global _L
    if _L is None:
        with open(LIB_PATH, encoding='utf-8') as f:
            _L = json.load(f)
        _overlay(_L, 'lib_lint')      # the words overlay (lib_w402.json)
    return _L


def _overlay(L, name):
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import lib_overlay
    lib_overlay.apply(L, name)


def rx(key, lang='en'):
    """Compiled pattern of lib_lint rx[key]; a {en, zh} entry is taken per language; a list compiles to a list."""
    k = (key, lang)
    if k not in _RX:
        node = lib()['rx'][key]
        if isinstance(node, dict):
            node = node.get(lang, node.get('en'))
        flags = re.M if key in _MULTI else 0
        if isinstance(node, list):
            _RX[k] = [re.compile(p, flags) for p in node]
        else:
            _RX[k] = re.compile(node, flags)
    return _RX[k]


def words(key):
    return lib()['words'][key]


def detect_lang(text):
    return 'zh' if len(HAN.findall(text or '')) > 200 else 'en'


class _Safe(dict):
    def __missing__(self, k):
        return ''


def _msg(key, msg_lang, **kw):
    node = lib()['msgs'].get(key) or lib()['msgs'][key.split('.')[0]]
    tpl = node.get(msg_lang) or node['en']
    try:
        return tpl.format_map(_Safe({k: ('' if v is None else v) for k, v in kw.items()}))
    except (ValueError, IndexError):
        return tpl


def _why(key, msg_lang, **kw):
    node = lib()['why'][key]
    return (node.get(msg_lang) or node['en']).format_map(_Safe(kw))


def _snip(s, n=70):
    s = ' '.join((s or '').split())
    return s if len(s) <= n else s[:n - 1] + '…'


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _fmt_t(t):
    return ('%g' % t) if _num(t) else str(t)


def _txt(v, lang):
    """A free-text field of resolved: str or {en, zh}."""
    if isinstance(v, dict):
        return v.get(lang) or v.get('en') or v.get('zh') or ''
    return v if isinstance(v, str) else ''


def _mask(text):
    """Same-length copy of text with the content of {...}, "..." and the curly-quoted spans blanked (offsets kept)."""
    def blank(m):
        g = m.group(0)
        return g[0] + ' ' * (len(g) - 2) + g[-1]
    return rx('protected').sub(blank, text)


def _protected_spans(text):
    return [(m.start(), m.end()) for m in rx('protected').finditer(text)]


# ---------------------------------------------------------------- the prompt model

class Doc:
    """The prompt split into blocks, shots, sub-blocks (ACTION, FRAME, ...), SHOT LIST rows and LINES ledger rows."""

    def __init__(self, text, blocks=None, lang=None, resolved=None):
        self.t = text or ''
        self.lang = lang if lang in ('en', 'zh') else detect_lang(self.t)
        self.m = _mask(self.t)
        self.R = resolved if isinstance(resolved, dict) else None
        self.blocks = []
        self.shots = {}
        self.rows = {}
        self.ledger = []
        self.head_end = None
        spans = self._from_blocks(blocks) if blocks else None
        if spans is None:
            spans = self._paragraphs()
        for name, s, e in spans:
            self._add(name, s, e)
        if self.head_end is None:
            self.head_end = len(self.t)
        self._starts = [b['s'] for b in self.blocks]
        self.rshots = _rshots(self.R)
        self.people = self._people()

    # -- parsing
    def _from_blocks(self, blocks):
        out, pos = [], 0
        for item in blocks:
            try:
                name, btxt = item[0], item[1]
            except (TypeError, IndexError, KeyError):
                return None
            if not isinstance(btxt, str) or not btxt.strip():
                continue
            i = self.t.find(btxt, pos)
            if i < 0:
                i = self.t.find(btxt.strip(), pos)
                if i < 0:
                    return None
                btxt = btxt.strip()
            out.append((str(name), i, i + len(btxt)))
            pos = i + len(btxt)
        return out or None

    def _paragraphs(self):
        out = []
        for m in PARA.finditer(self.t):
            s, e = m.start(), m.end()
            first = self.t[s:self.t.find('\n', s, e) if '\n' in self.t[s:e] else e]
            sh = rx('shot_head').match(first.strip())
            if sh:
                out.append(('SHOT %s' % sh.group(1), s, e))
                continue
            bh = rx('block_head').match(first.strip())
            if bh:
                out.append((bh.group(1).strip(), s, e))
            elif out and not out[-1][0].startswith('SHOT '):
                out[-1] = (out[-1][0], out[-1][1], e)     # a continuation paragraph of the previous block
            else:
                out.append(('TEXT', s, e))
        return out

    def _add(self, name, s, e):
        blk = {'name': name, 's': s, 'e': e, 'shot': None}
        first_end = self.t.find('\n', s, e)
        first = self.t[s:first_end if first_end >= 0 else e].strip()
        sh = rx('shot_head').match(first) if name.upper().startswith('SHOT') and not name.upper().startswith('SHOT LIST') else None
        if sh:
            n = int(sh.group(1))
            su = re.search(r'(?:set-up |视点)([A-Za-z0-9_]+)', first)
            shot = {'n': n, 'ts': float(sh.group(2)), 'te': float(sh.group(3)), 'setup': su.group(1) if su else None,
                    's': s, 'e': e, 'subs': self._subs(s, e)}
            shot['do'] = self._do_span(shot)
            if n not in self.shots:
                self.shots[n] = shot
            blk['shot'] = n
            blk['name'] = 'SHOT %d' % n
            if self.head_end is None:
                self.head_end = s
        elif name.upper().startswith('SHOT LIST'):
            for m in rx('row_head').finditer(self.t, s, e):
                le = self.t.find('\n', m.start(), e)
                self.rows[int(m.group(1))] = (m.start(), le if le >= 0 else e)
        elif name.upper() == 'LINES':
            for m in rx('ledger_row', self.lang).finditer(self.t, s, e):
                le = self.t.find('\n', m.start(), e)
                shot = int(m.group(2)) if m.group(2) else (int(m.group(3)) if m.group(3) else None)
                self.ledger.append({'n': int(m.group(1)), 'shot': shot, 'a': float(m.group(5)), 's': m.start(),
                                    'e': le if le >= 0 else e})
        self.blocks.append(blk)

    def _subs(self, s, e):
        subs = {}
        cur, cur_s, cur_cs = 'HEAD', s, s
        i = s
        while i < e:
            j = self.t.find('\n', i, e)
            j = e if j < 0 else j
            m = rx('sub_head').match(self.t, i, j) if i != s else None
            if m:
                subs.setdefault(cur, (cur_s, cur_cs, i - 1 if i > cur_s else i))
                cur, cur_s, cur_cs = m.group(1), i, m.end()
            i = j + 1
        subs.setdefault(cur, (cur_s, cur_cs, e))
        return subs

    def _do_span(self, shot):
        a = shot['subs'].get('ACTION')
        if not a:
            return None
        _, cs, e = a
        m = rx('do_end', self.lang).search(self.m, cs, e)
        de = m.start() if m else e
        return (cs, de) if de > cs else None

    def _people(self):
        """tag -> kind: resolved people first, else the person reference lines of REFERENCES."""
        out = {}
        if self.R and isinstance(self.R.get('people'), dict):
            for tag, p in self.R['people'].items():
                out[tag] = (p.get('kind') if isinstance(p, dict) else None) or 'person'
            return out
        refs = self.block('REFERENCES')
        if refs:
            for m in rx('ref_person', self.lang).finditer(self.t, refs['s'], refs['e']):
                out[m.group(1)] = 'person'
        return out

    # -- lookups
    def block(self, name):
        for b in self.blocks:
            if b['name'].upper() == name.upper():
                return b
        return None

    def blocks_named(self, *names):
        up = {n.upper() for n in names}
        return [b for b in self.blocks if b['name'].upper() in up]

    def loc(self, pos):
        """(shot n or None, label) of a character offset."""
        i = bisect.bisect_right(self._starts, pos) - 1
        if i < 0:
            return None, 'TEXT'
        b = self.blocks[i]
        if b['shot'] is not None:
            sh = self.shots.get(b['shot'])
            if sh:
                for k, (ss, cs, se) in sh['subs'].items():
                    if ss <= pos <= se:
                        return b['shot'], '%s %s' % (b['name'], k) if k != 'HEAD' else b['name']
            return b['shot'], b['name']
        if b['name'].upper().startswith('SHOT LIST'):
            for n, (rs, re_) in self.rows.items():
                if rs <= pos <= re_:
                    return n, 'SHOT LIST row %d' % n
        return None, b['name']

    def field(self, label):
        F = lib()['fields']
        parts = label.split()
        for k in (label, parts[-1] if parts else '', ' '.join(parts[2:]) if len(parts) > 2 else ''):
            if k in F:
                return F[k]
        if label.startswith('SHOT LIST'):
            return F['SHOT LIST']
        return F['TEXT']

    def sub(self, n, name):
        sh = self.shots.get(n)
        if not sh or name not in sh['subs']:
            return None
        return sh['subs'][name]

    def sub_text(self, n, name, masked=True):
        s = self.sub(n, name)
        if not s:
            return '', 0
        src = self.m if masked else self.t
        return src[s[1]:s[2]], s[1]

    def do_text(self, n):
        """The writer's `do` for shot n: resolved do_final first, else the head of ACTION (text-only)."""
        r = self.rshots.get(n)
        if r is not None and r.get('do_final'):
            return _txt(r['do_final'], self.lang)
        sh = self.shots.get(n)
        if not sh or not sh.get('do'):
            return ''
        s, e = sh['do']
        return self.t[s:e]

    def head(self):
        return self.t[:self.head_end]

    def sentences(self, s, e, src=None):
        src = self.m if src is None else src
        out, i = [], s
        for m in rx('sentence_end', self.lang).finditer(src, s, e):
            if m.end() > i:
                out.append((i, m.end()))
            i = m.end()
        if i < e:
            out.append((i, e))
        return out


def _rshots(R):
    """resolved shots by 1-based number (v2 'i' is 0-based; v1 'n' is 1-based)."""
    out = {}
    if not R or not isinstance(R.get('shots'), list):
        return out
    for idx, s in enumerate(R['shots']):
        if not isinstance(s, dict):
            continue
        if _num(s.get('i')):
            n = int(s['i']) + 1
        elif _num(s.get('n')):
            n = int(s['n'])
        else:
            n = idx + 1
        out[n] = s
    return out


def _v2(R):
    return bool(R) and R.get('version') == 2


def _first_tag(s):
    m = re.search(r'@[A-Za-z0-9_]+', s or '')
    return m.group(0) if m else None


def _sentences_str(s, lang):
    out, i = [], 0
    for m in rx('sentence_end', lang).finditer(s):
        out.append(s[i:m.end()])
        i = m.end()
    if i < len(s):
        out.append(s[i:])
    return [x for x in out if x.strip()]


def _about(sents, who):
    """Sentences of a `do` about `who`: those whose first tag is who, and tag-less ones that follow them."""
    out, cur = [], None
    for s in sents:
        ft = _first_tag(s)
        if ft:
            cur = ft
        if cur == who:
            out.append(s)
    return out


def _tok(s):
    h = len(HAN.findall(s))
    return h / 1.3 + (len(s) - h) / 4.0


class _Out:
    def __init__(self, d, msg_lang):
        self.d = d
        self.ml = msg_lang
        self.items = []
        self.seen = set()

    def add(self, code, sev, shot, mkey, hint, **kw):
        hint = dict(hint or {})
        hint.setdefault('rule', mkey if '.' in mkey or not mkey.startswith(code) else code)
        if shot is not None:
            hint.setdefault('shot', shot)
        kw.setdefault('shot', shot)
        msg = _msg(mkey, self.ml, **kw)
        key = (code, shot, msg)
        if key in self.seen:
            return
        self.seen.add(key)
        self.items.append({'code': code, 'severity': sev, 'shot': shot, 'msg': msg, 'hint': hint})


# ---------------------------------------------------------------- L05 engine (shared by lint and normalise)

def _subject_resolver(d):
    """For a subject-less quote ("as and yanks her head back") find the subject in the shot's ACTION: the first tag of
    the sentence that holds the clause, when no other (non-possessive) tag stands between it and the clause."""
    def resolve(pos, clause):
        n, _ = d.loc(pos)
        a = d.sub(n, 'ACTION') if n is not None else None
        key = ' '.join(clause.split())[:40]
        if not a or len(key) < 6:
            return None
        action = d.t[a[1]:a[2]]
        i = action.find(key)
        if i < 0:
            return None
        ss = 0
        for m in rx('sentence_end', d.lang).finditer(action, 0, i):
            ss = m.end()
        tags = [m.group(0) for m in re.finditer(r"@[A-Za-z0-9_]+(?: ?'s\b)?", action[ss:i])]
        if not tags or tags[0].endswith("'s"):
            return None
        first = tags[0]
        if any(not t.endswith("'s") and t != first for t in tags[1:]):
            return None
        return first
    return resolve


def _l05_hits(text, masked, lang, subj=None):
    """[(rule, s, e, replacement or None)] for the junk patterns, on unprotected text only. A replacement with TAG needs
    subj(pos, clause) -> @tag (normalise passes a resolver built on the prompt); without a subject it is None."""
    out = []
    for rule, pat, repl in lib()['rx']['L05'][lang]:
        k = ('L05', lang, rule)
        if k not in _RX:
            _RX[k] = re.compile(pat)
        for m in _RX[k].finditer(masked):
            if rule == 'poss_article_glued' and m.group(1).lower() in _CONTRACT:
                continue
            r = None
            if repl is not None:
                r = m.expand(repl)
                if 'TAG' in r:
                    ce = re.search(r'[,;:.\n]', masked[m.end():m.end() + 200])
                    clause = masked[m.end():m.end() + (ce.start() if ce else 200)]
                    tag = subj(m.start(), clause) if subj else None
                    r = r.replace('TAG', tag) if tag else None
            elif rule == 'poss_article_glued':
                r = m.group(1) + "'s "
            out.append((rule, m.start(), m.end(), r))
    out.sort(key=lambda x: (x[1], x[2]))
    return out


_CONTRACT = {'it', 'that', 'what', 'there', 'here', 'who', 'where', 'he', 'she', 'this', 'let', 'how', 'when', 'why',
             'everyone', 'everything', 'nothing', 'someone', 'something', 'one', 'everybody', 'nobody', 'somebody',
             'today', 'life', 'which'}


_BRACKETS = ' \t[]【】'


def _dup_hits(masked, s, e, lang):
    """Doubled identical items (clauses, sources) within one line of a block: [(item, s_sep, e_item)]; the span runs
    from the separator before the second copy to its end, brackets kept outside the span."""
    out = []
    sep = rx('L05_items', lang)
    head = rx('sub_head')
    bhead = rx('block_head')
    i = s
    while i < e:
        j = masked.find('\n', i, e)
        j = e if j < 0 else j
        hm = head.match(masked, i, j) or bhead.match(masked, i, j)
        start = hm.end() if hm else i
        seen = set()
        pos = start
        prev_sep = start
        for m in list(sep.finditer(masked, start, j)) + [None]:
            ie = m.start() if m else j
            item = masked[pos:ie]
            core = item.strip(_BRACKETS)
            norm = ' '.join(core.split()).lower()
            if '@' in item:
                seen = set()          # a new person's entry (voices, sides) starts its own list
            ok = not any(c in item for c in '{}"“”') and '  ' not in core
            if ok and ((lang == 'zh' and len(HAN.findall(norm)) >= 4) or (lang == 'en' and len(norm.split()) >= 2 and len(norm) >= 8)):
                if norm in seen:
                    if masked[prev_sep] in '(（':
                        # the copy opens a bracket: drop it with the separator after it, keep the bracket
                        if m and masked[m.start()] not in ')）':
                            out.append((norm, prev_sep + 1, m.end() + (1 if masked[m.end():m.end() + 1] == ' ' else 0)))
                    else:
                        out.append((norm, prev_sep, ie))
                seen.add(norm)
            if m:
                prev_sep = m.start()
                pos = m.end()
        i = j + 1
    return out


def normalise(text, lang=None):
    """Safe grammar fixes (L05). Never touches text inside {...}, "..." or the curly-quoted spans.
    Returns (new_text, edits); edits = [{'rule', 'before', 'after', 'at'}] (at = offset in the text of that pass)."""
    lang = lang if lang in ('en', 'zh') else detect_lang(text or '')
    edits = []
    cur = text or ''
    for _ in range(3):
        masked = _mask(cur)
        prot = _protected_spans(cur)
        pstarts = [p[0] for p in prot]

        def in_prot(s, e):
            k = bisect.bisect_right(pstarts, e) - 1
            while k >= 0:
                ps, pe = prot[k]
                if pe <= s:
                    break
                if ps < e and s < pe:
                    return True
                k -= 1
            return False

        d = Doc(cur, None, lang)
        hits = [(r, s, e, x) for r, s, e, x in _l05_hits(cur, masked, lang, _subject_resolver(d)) if x is not None]
        for b in d.blocks:
            if b['shot'] is not None:
                sh = d.shots[b['shot']]
                for k, (ss, cs, se) in sh['subs'].items():
                    if k in words('dedupe_blocks'):
                        hits += [('dup_item', a, z, '') for _, a, z in _dup_hits(masked, cs, se, lang)]
            elif b['name'].upper() in words('dedupe_blocks'):
                hits += [('dup_item', a, z, '') for _, a, z in _dup_hits(masked, b['s'], b['e'], lang)]
        hits.sort(key=lambda x: (x[1], x[2]))
        chosen, last = [], -1
        for h in hits:
            if h[1] >= last and not in_prot(h[1], h[2]):
                chosen.append(h)
                last = h[2]
        if not chosen:
            break
        parts, pos = [], 0
        for rule, s, e, rep in chosen:
            parts.append(cur[pos:s])
            parts.append(rep)
            edits.append({'rule': rule, 'before': cur[s:e], 'after': rep, 'at': s})
            pos = e
        parts.append(cur[pos:])
        cur = ''.join(parts)
    return cur, edits


# ---------------------------------------------------------------- checks

def c01(d, o):
    lines = set()
    for r in d.rshots.values():
        for ln in r.get('lines') or []:
            if isinstance(ln, dict) and isinstance(ln.get('words'), str):
                lines.add(ln['words'].strip())
    for m in rx('placeholder').finditer(d.t):
        if m.group(1) in lines:
            continue
        n, label = d.loc(m.start())
        o.add('L01', 'error', n, 'L01', {'engine_bug': 'fill', 'placeholder': m.group(1), 'block': label, 'at': m.start()},
              block=label, what=m.group(0))


def c02(d, o):
    for p in rx('L02', d.lang):
        for m in p.finditer(d.m):
            n, label = d.loc(m.start())
            o.add('L02', 'error', n, 'L02', {'field': d.field(label), 'block': label, 'at': m.start()},
                  block=label, what=_snip(d.m[max(0, m.start() - 12):m.end() + 8], 40), field=d.field(label))


def c03(d, o):
    blank = rx('L03_blank').sub(lambda m: ' ' * len(m.group(0)), d.m)
    by = {}
    if d.lang == 'zh':
        ok = set(words('latin_ok'))
        for m in rx('L03_latin').finditer(blank):
            w = m.group(0)
            if w.lower() in ok:
                continue
            by.setdefault(d.loc(m.start()), []).append((m.start(), w))
    else:
        for m in rx('L03_han').finditer(blank):
            by.setdefault(d.loc(m.start()), []).append((m.start(), m.group(0)))
    for (n, label), hits in sorted(by.items(), key=lambda x: x[1][0][0]):
        ws = []
        for _, w in hits:
            if w not in ws:
                ws.append(w)
        o.add('L03', 'error', n, 'L03.' + d.lang, {'translate': {'field': d.field(label), 'words': ws[:8]}, 'block': label,
                                                  'at': hits[0][0]},
              block=label, what=', '.join(ws[:6]), field=d.field(label))


def c04(d, o):
    R = d.R
    if not _v2(R):
        return
    W = lib()['words']

    def bad(path, problem):
        o.add('L04', 'error', None, 'L04', {'field': path, 'engine_bug': 'resolved v2'}, what='%s %s' % (path, problem), field=path)

    ppl = R.get('people')
    if ppl is not None and not isinstance(ppl, dict):
        bad('people', 'is not an object')
        ppl = {}
    for tag, p in (ppl or {}).items():
        if not isinstance(p, dict):
            bad('people.%s' % tag, 'is not an object')
            continue
        if p.get('kind') is not None and p['kind'] not in W['kinds']:
            bad('people.%s.kind' % tag, 'is %r, not one of %s' % (p['kind'], '/'.join(W['kinds'])))
        if p.get('count') is not None and (not isinstance(p['count'], int) or isinstance(p['count'], bool) or p['count'] < 1):
            bad('people.%s.count' % tag, 'is %r, not a whole number >= 1' % (p['count'],))
        if p.get('one_arm') not in (None, 'left', 'right'):
            bad('people.%s.one_arm' % tag, 'is %r, not null/left/right' % (p['one_arm'],))
    shots = R.get('shots')
    if not isinstance(shots, list):
        bad('shots', 'is not a list')
        return
    for idx, s in enumerate(shots):
        P = 'shots[%d]' % idx
        if not isinstance(s, dict):
            bad(P, 'is not an object')
            continue
        if not isinstance(s.get('i'), int):
            bad(P + '.i', 'is missing or not an integer')
        if not (_num(s.get('ts')) and _num(s.get('te')) and s['ts'] < s['te']):
            bad(P + '.ts/te', 'are missing or not ts < te')
        for k in ('present', 'speakers', 'listeners', 'order'):
            if k in s and not (isinstance(s[k], list) and all(isinstance(x, str) for x in s[k])):
                bad('%s.%s' % (P, k), 'is not a list of tags')
        for k in ('sees', 'gaze', 'hands_busy', 'behind'):
            if k in s and s[k] is not None and not isinstance(s[k], dict):
                bad('%s.%s' % (P, k), 'is not an object')
        for tag, v in (s.get('sees') or {}).items() if isinstance(s.get('sees'), dict) else []:
            if v not in W['sees']:
                bad('%s.sees.%s' % (P, tag), 'is %r, not one of %s' % (v, '/'.join(W['sees'])))
        if s.get('held_by_kind') is not None and s['held_by_kind'] not in W['held_by_kinds']:
            bad(P + '.held_by_kind', 'is %r, not one of %s' % (s['held_by_kind'], '/'.join(W['held_by_kinds'])))
        if s.get('angle_class') is not None and not isinstance(s['angle_class'], str):
            bad(P + '.angle_class', 'is not a string')
        if 'marks_in_view' in s and not (isinstance(s['marks_in_view'], list) and all(
                isinstance(x, (list, tuple)) and len(x) == 2 for x in s['marks_in_view'])):
            bad(P + '.marks_in_view', 'is not a list of [mark, side] pairs')
        if 'do_final' in s and s['do_final'] is not None and not isinstance(s['do_final'], (str, dict)):
            bad(P + '.do_final', 'is not a string or {en, zh}')
        for j, ln in enumerate(s.get('lines') or []):
            LP = '%s.lines[%d]' % (P, j)
            if not isinstance(ln, dict):
                bad(LP, 'is not an object')
                continue
            if not isinstance(ln.get('words'), str):
                bad(LP + '.words', 'is not a string')
            if not (_num(ln.get('a')) and _num(ln.get('b')) and ln['a'] <= ln['b']):
                bad(LP + '.a/b', 'are missing or not a <= b')
            if 'vo' in ln and not isinstance(ln['vo'], bool):
                bad(LP + '.vo', 'is not true/false')
        for j, ev in enumerate(s.get('events') or []):
            if not (isinstance(ev, dict) and _num(ev.get('t'))):
                bad('%s.events[%d]' % (P, j), 'has no number t')
        for j, pr in enumerate(s.get('props') or []):
            if not (isinstance(pr, dict) and isinstance(pr.get('key'), str)):
                bad('%s.props[%d]' % (P, j), 'has no key')


def c05(d, o):
    for rule, s, e, rep in _l05_hits(d.t, d.m, d.lang, _subject_resolver(d)):
        n, label = d.loc(s)
        what = d.t[max(0, s - 15):e + 15]
        if rep is None and rule in ('as_conj', 'as_verb'):
            o.add('L05', 'fix', n, 'L05.subject', {'normalise': False, 'prepend_subject': True, 'rule': 'L05.' + rule,
                                                    'block': label, 'at': s},
                  block=label, what=_snip(d.t[s:e + 30], 50), rule=rule)
        elif rep is not None:
            o.add('L05', 'fix', n, 'L05', {'normalise': True, 'rule': 'L05.' + rule, 'block': label, 'at': s},
                  block=label, what=_snip(what, 60), rule=rule)
        else:
            o.add('L05', 'error', n, 'L05.nofix', {'normalise': False, 'rule': 'L05.' + rule, 'field': d.field(label),
                                                    'block': label, 'at': s},
                  block=label, what=_snip(what, 60), rule=rule, field=d.field(label))
    dedupe = set(words('dedupe_blocks'))
    for b in d.blocks:
        spans = []
        if b['shot'] is not None:
            for k, (ss, cs, se) in d.shots[b['shot']]['subs'].items():
                if k in dedupe:
                    spans.append((cs, se))
        elif b['name'].upper() in dedupe:
            spans.append((b['s'], b['e']))
        for s, e in spans:
            for item, a, z in _dup_hits(d.m, s, e, d.lang):
                n, label = d.loc(a)
                o.add('L05', 'fix', n, 'L05.dup', {'normalise': True, 'rule': 'L05.dup', 'block': label, 'at': a},
                      block=label, what=_snip(item, 60))


def c06(d, o):
    if d.lang != 'en':
        return
    bad_first = rx('L06_bad_first')
    verbs = set(words('verbs3'))
    for n, sh in sorted(d.shots.items()):
        do = d.do_text(n)
        for sub in ('CAMERA', 'FOCUS'):
            seg, off = d.sub_text(n, sub)
            raw, _ = d.sub_text(n, sub, masked=False)
            for m in rx('L06_clause').finditer(seg):
                clause = m.group(1).strip()
                if not clause:
                    continue
                first = clause.split()[0]
                if first[0] == '@' or first[0].isupper() or first in ('and', 'or', 'but', 'then') or (
                        first in verbs and m.group(0).split()[0] in ('as', 'when', 'while')):
                    pass      # no subject either, but L05 (as_conj / as_verb) owns these
                elif bad_first.match(clause) or first in verbs:
                    o.add('L06', 'fix', n, 'L06.subject', {'prepend_subject': True, 'field': 'beat do', 'block': 'SHOT %d %s' % (n, sub),
                                                            'at': off + m.start()},
                          block=sub, what=_snip(m.group(0), 60))
                    continue
                if do:
                    rc = raw[m.start(1):m.end(1)].rstrip()
                    starts = [0] + [k + 1 for k, c in enumerate(rc) if c == ' ']
                    for ws in starts:
                        cand = rc[ws:]
                        if len(cand) < 10:
                            break
                        idx = do.find(cand)
                        if idx >= 0:
                            nxt = do[idx + len(cand):idx + len(cand) + 1]
                            if nxt.isalpha():
                                o.add('L06', 'fix', n, 'L06.cut', {'quote_whole_clause': True, 'block': 'SHOT %d %s' % (n, sub),
                                                                    'at': off + m.start()},
                                      block=sub, what=_snip(rc[-40:], 45))
                            break


def _fix_list(R):
    out = []
    for i, f in enumerate((R or {}).get('fixes') or []):
        if isinstance(f, dict):
            out.append((i, f.get('code') or f.get('fix') or '', f.get('where') or '', f.get('before'), f.get('after')))
        elif isinstance(f, (list, tuple)) and len(f) >= 4:
            out.append((i, f[1], f[0], f[2], f[3]))
    return out


def c07(d, o):
    W = re.compile(r"[\w'’㐀-鿿]+")
    keep = set(words('delete_ok'))
    for i, code, where, before, after in _fix_list(d.R):
        if not isinstance(before, str) or not isinstance(after, str):
            continue
        if code in keep:
            continue        # a fixer whose job is to take words out (a simile) is not a deleting bug
        for p in rx('protected').finditer(before):
            if p.group(0) not in after:
                o.add('L07', 'error', None, 'L07.quote', {'revert_fix': i, 'engine_bug': code}, fix=code, what=where,
                      before=_snip(p.group(0), 50))
                break
        bw, aw = W.findall(before), W.findall(after)
        if HAN.search(before):
            bw, aw = list(''.join(bw)), list(''.join(aw))
        if len(aw) < len(bw):
            rest = list(aw)       # after's words are a subsequence of before's: words were deleted, none replaced
            for w in bw:
                if rest and rest[0] == w:
                    rest.pop(0)
            if not rest:
                o.add('L07', 'error', None, 'L07.delete', {'revert_fix': i, 'engine_bug': code}, fix=code, what=where,
                      before=_snip(before, 50), after=_snip(after, 50))


_SOUND_RX = re.compile(r'([一-鿿])\1([一-鿿])\2|([一-鿿])([一-鿿])\3\4|([一-鿿])\5')


def _sound_words(s):
    """Sound words in s: the listed ones, and reduplications (AA, AABB, ABAB) built on a sound character
    (湿漉漉 or 慢慢 are not sounds; 嘎吱嘎吱 and 咚咚 are)."""
    chars = set(words('sound_chars_zh'))
    found = [w for w in words('sound_words_zh') if w in s]
    for m in _SOUND_RX.finditer(s):
        if any(c in chars for c in m.group(0)):
            found.append(m.group(0))
    return found


def c08(d, o):
    for i, code, where, before, after in _fix_list(d.R):
        if not isinstance(before, str) or not isinstance(after, str) or 'ZH' not in str(code).upper():
            continue
        for w in _sound_words(before):
            if w not in after:
                o.add('L08', 'fix', None, 'L08', {'revert_fix': i, 'sound': w}, fix=code, what=w)
                break


def c09(d, o):
    m = rx('first_frame').search(d.t)
    if not m:
        return
    join = (d.R or {}).get('join') if d.R else None
    if isinstance(join, dict) and join.get('start_frame') and join.get('route') == 'last_frame':
        return
    if isinstance(join, dict) and join.get('start_frame') and join.get('route') != 'last_frame':
        why = _why('L09.route', o.ml, route=join.get('route'))
    else:
        why = _why('L09.nostart', o.ml)
    o.add('L09', 'fix', None, 'L09', {'drop_block': 'FIRST FRAME', 'at': m.start(), 'field': 'spec surface.start_frame'}, why=why)


def c10(d, o):
    if not d.rshots or not d.people:
        return
    persons = {t for t, k in d.people.items() if k in ('person', 'animal', 'group', 'being')}
    # a far figure is named in its own "Far:" line of every shot, outside the plan's presence
    far = {t for t, p in ((d.R or {}).get('people') or {}).items() if isinstance(p, dict) and p.get('far')}
    persons -= far
    for n, r in sorted(d.rshots.items()):
        if not isinstance(r.get('present'), list):
            continue
        present = set(r['present'])
        vo = {ln.get('who') for ln in r.get('lines') or [] if isinstance(ln, dict) and ln.get('vo')}
        do = d.do_text(n)
        spans = []
        sh = d.shots.get(n)
        if sh:
            spans.append((sh['s'], sh['e']))
        if n in d.rows:
            spans.append(d.rows[n])
        for s, e in spans:
            seg = d.m[s:e]
            for m in re.finditer(r'@[A-Za-z0-9_]+', seg):
                tag = m.group(0)
                if tag not in persons or tag in present or tag in vo:
                    continue
                if do and tag in do:
                    # the writer's own words may name an absent person; flag only outside the do text
                    pos = s + m.start()
                    if sh and sh.get('do') and sh['do'][0] <= pos < sh['do'][1]:
                        continue
                ctx = d.t[max(s, s + m.start() - 30):s + m.end() + 25]
                _, label = d.loc(s + m.start())
                o.add('L10', 'fix', n, 'L10', {'exclude_tag': tag, 'block': label, 'at': s + m.start()},
                      who=tag, block=label, what=_snip(ctx, 60))


def _speakers_text(d, n):
    seg, off = d.sub_text(n, 'ACTION')
    return [(m.group(1), off + m.start()) for m in rx('says', d.lang).finditer(seg)]


def c11(d, o):
    for n, sh in sorted(d.shots.items()):
        seg, off = d.sub_text(n, 'ACTION')
        if not seg:
            continue
        sp = _speakers_text(d, n)
        r = d.rshots.get(n) or {}
        speakers = set(r['speakers']) if isinstance(r.get('speakers'), list) else {t for t, _ in sp}
        has_line = bool(sp) or bool(r.get('lines')) or ('{' in seg)
        # listener cue sentences "@x — feel: lips closed ... the line it hears"
        for cm in rx('cue_owner', d.lang).finditer(seg):
            who = cm.group(1)
            se = rx('sentence_end', d.lang).search(seg, cm.end())
            sent = seg[cm.start():se.end() if se else len(seg)]
            lm = rx('L11_listener_cue', d.lang).search(sent)
            if lm and who in speakers:
                o.add('L11', 'fix', n, 'L11.speaker', {'cue_role': 'speaker', 'who': who, 'block': 'SHOT %d ACTION' % n,
                                                        'at': off + cm.start()},
                      who=who, what=lm.group(0))
        # "@y listens" right after @y's own line
        for lm in rx('L11_listens', d.lang).finditer(seg):
            who = lm.group(1)
            before = [t for t, p in sp if p < off + lm.start()]
            if before and before[-1] == who:
                o.add('L11', 'fix', n, 'L11.speaker', {'cue_role': 'speaker', 'who': who, 'block': 'SHOT %d ACTION' % n,
                                                        'at': off + lm.start()},
                      who=who, what=lm.group(0))
        if not has_line:
            nm = rx('L11_needs_line', d.lang).search(seg)
            if nm:
                o.add('L11', 'fix', n, 'L11.noline', {'cue_role': 'no_line', 'block': 'SHOT %d ACTION' % n, 'at': off + nm.start()},
                      what=nm.group(0))


def _cue_owner_before(d, seg, pos):
    last = None
    for cm in rx('cue_owner', d.lang).finditer(seg, 0, pos):
        last = cm.group(1)
    return last


def c12(d, o):
    busy_rx = rx('L12_busy', d.lang)
    for n, sh in sorted(d.shots.items()):
        seg, off = d.sub_text(n, 'ACTION')
        r = d.rshots.get(n) or {}
        hb = r.get('hands_busy') if isinstance(r.get('hands_busy'), dict) else None
        for m in rx('L12_cue', d.lang).finditer(seg):
            who = _cue_owner_before(d, seg, m.start())
            if not who:
                continue
            why = None
            if hb is not None:
                if who in hb:
                    why = _txt(hb[who], d.lang) or 'hands_busy'
            else:
                do = d.do_text(n)
                for s in _about(_sentences_str(do, d.lang), who):
                    bm = busy_rx.search(s)
                    if bm and not rx('L12_hands_down', d.lang).search(s):
                        why = _snip(s[max(0, bm.start() - 25):bm.end() + 15], 50)
                        break
            if why:
                o.add('L12', 'fix', n, 'L12', {'drop_slot': 'hands', 'who': who, 'block': 'SHOT %d ACTION' % n, 'at': off + m.start()},
                      who=who, what=m.group(0), why=why)


def _approach_by(d, do, who):
    ap = rx('L13_approach', d.lang)
    for s in _sentences_str(do, d.lang):
        for m in ap.finditer(s):
            subj = _nearest_tag_in(s, m.start())
            if subj == who or subj is None:
                return True
    return False


def _nearest_tag_in(s, pos):
    tags = list(re.finditer(r'@[A-Za-z0-9_]+', s[:pos]))
    return tags[-1].group(0) if tags else None


def c13(d, o):
    for n, sh in sorted(d.shots.items()):
        seg, off = d.sub_text(n, 'CAMERA')
        r = d.rshots.get(n) or {}
        do = d.do_text(n)
        m = rx('L13_camera', d.lang).search(seg)
        if m:
            who = m.group(1)
            if not _approach_by(d, do, who):
                o.add('L13', 'fix', n, 'L13', {'exclude_move': 'pushed_back', 'who': who, 'block': 'SHOT %d CAMERA' % n,
                                                'at': off + m.start()},
                      who=who, what=_snip(m.group(0), 60))
        elif r.get('move') == 'pushed_back' and do and r.get('who'):
            if not _approach_by(d, do, r['who']):
                o.add('L13', 'fix', n, 'L13', {'exclude_move': 'pushed_back', 'who': r['who']}, who=r['who'], what='pushed_back')


def c14(d, o):
    for n, sh in sorted(d.shots.items()):
        seg, off = d.sub_text(n, 'ACTION')
        if not seg:
            continue
        do = d.do_text(n)
        r = d.rshots.get(n) or {}
        gaze = r.get('gaze') if isinstance(r.get('gaze'), dict) else None
        for m in rx('L14_last_look', d.lang).finditer(seg):
            who = _cue_owner_before(d, seg, m.start()) or r.get('who')
            if rx('L14_look_back', d.lang).search(do):
                continue
            bt = rx('L14_back_turned', d.lang).search(do)
            why = _why('L14.back', o.ml, x=_snip(bt.group(0), 30)) if bt else ''
            o.add('L14', 'fix', n, 'L14.last', {'cue_role': 'exit_back', 'who': who, 'block': 'SHOT %d ACTION' % n, 'at': off + m.start()},
                  who=who, what=m.group(0), why=why)
        for m in rx('L14_cue_eyes', d.lang).finditer(seg):
            target = m.group(1)
            who = _cue_owner_before(d, seg, m.start())
            if not who or who == target:
                continue
            gz = None
            if gaze is not None:
                g = gaze.get(who)
                if g and g != target:
                    gz = g
            else:
                about = ' '.join(_about(_sentences_str(do, d.lang), who))
                bm = rx('L14_do_back_to', d.lang).search(about)
                if bm and target in [x for x in bm.groups() if x]:
                    gz = '(%s)' % _snip(bm.group(0), 40)
                else:
                    targets = [x.group(1).strip() for x in rx('L14_do_look', d.lang).finditer(about)]
                    if targets and not any(target in t for t in targets) and target not in about \
                            and not rx('L14_do_pronoun_look', d.lang).search(about):
                        gz = targets[0]
            if gz:
                hint = {'set_toward': None if gz.startswith('(') else gz, 'who': who, 'block': 'SHOT %d ACTION' % n, 'at': off + m.start()}
                if gz.startswith('('):
                    hint['back_to'] = target
                o.add('L14', 'fix', n, 'L14.back' if gz.startswith('(') else 'L14.gaze', hint,
                      who=who, target=target, what=_snip(m.group(0), 40), gaze=gz.strip('()'))


def c15(d, o):
    for n, sh in sorted(d.shots.items()):
        seg, off = d.sub_text(n, 'FRAME')
        m = rx('L15_frame', d.lang).search(seg)
        r = d.rshots.get(n) or {}
        owner = m.group(1) if m else (r.get('to') if r.get('angle') == 'along_arm' else None)
        if not owner:
            continue
        do = d.do_text(n)
        if not do:
            continue
        subj, found = None, False
        for s in _sentences_str(do, d.lang):
            am = rx('L15_arm', d.lang).search(s)
            if am:
                found = True
                subj = _nearest_tag_in(s, am.start()) or _first_tag(s)
                break
        if not found:
            o.add('L15', 'fix', n, 'L15', {'exclude_angle': 'along_arm', 'block': 'SHOT %d FRAME' % n, 'at': off + (m.start() if m else 0)},
                  owner=owner, why=_why('L15.noverb', o.ml), action=_why('L15.act_drop', o.ml))
        elif subj and subj != owner:
            o.add('L15', 'fix', n, 'L15', {'arm_owner': subj, 'block': 'SHOT %d FRAME' % n, 'at': off + (m.start() if m else 0)},
                  owner=owner, why=_why('L15.other', o.ml, x=subj), action=_why('L15.act_swap', o.ml, x=subj))


def c16(d, o):
    two = set(words('two_classes'))
    for n, sh in sorted(d.shots.items()):
        seg, off = d.sub_text(n, 'FRAME')
        r = d.rshots.get(n) or {}
        if seg and rx('L16_both_sharp', d.lang).search(seg):
            pm = rx('L16_person_soft', d.lang).search(seg)
            if pm:
                who = next((g for g in pm.groups() if g), '')
                o.add('L16', 'fix', n, 'L16', {'held_by_from': ['fg', 'landmark', 'thing'], 'block': 'SHOT %d FRAME' % n,
                                                'at': off + pm.start()},
                      who=who, what=_snip(pm.group(0), 50))
                continue
        if r.get('angle_class') in two and r.get('held_by_kind') == 'person':
            o.add('L16', 'fix', n, 'L16', {'held_by_from': ['fg', 'landmark', 'thing']}, who=r.get('held_by') or '',
                  what=_txt(r.get('held_by'), d.lang))


def c17(d, o):
    for n, sh in sorted(d.shots.items()):
        seg, off = d.sub_text(n, 'FRAME')
        r = d.rshots.get(n) or {}
        do = d.do_text(n)
        viewer = target = None
        m = rx('L17_pov', d.lang).search(seg) if seg else None
        if m:
            viewer, target = m.group(1), m.group(2).strip()
        elif r.get('angle') == 'pov':
            viewer, target = r.get('who'), r.get('to')
        if not viewer:
            continue
        hint = {'exclude_angle': 'pov', 'block': 'SHOT %d FRAME' % n, 'at': off + (m.start() if m else 0)}
        if d.people.get(viewer) == 'animal':
            o.add('L17', 'fix', n, 'L17', hint, why=_why('L17.animal', o.ml, x=viewer))
            continue
        if target and target.startswith('@'):
            gaze = (r.get('gaze') or {}).get(viewer) if isinstance(r.get('gaze'), dict) else None
            if gaze is not None:
                ok = gaze == target
            else:
                ok = _looks_at(d, do, target)
            if not ok:
                o.add('L17', 'fix', n, 'L17', hint, why=_why('L17.target', o.ml, x=target))


def _looks_at(d, do, target):
    """`do` gives a look at target: a sentence holds the tag and a look verb, or a pronoun/kin look (assumed the partner)."""
    lk = rx('L17_look', d.lang)
    for s in _sentences_str(do, d.lang):
        if target in s and lk.search(s):
            return True
    return bool(rx('L14_do_pronoun_look', d.lang).search(do))


def c18(d, o):
    animals = [t for t, k in d.people.items() if k == 'animal']
    if not animals:
        return
    hum = rx('L18_human', d.lang)
    for b in d.blocks:
        for s, e in d.sentences(b['s'], b['e']):
            sent = d.m[s:e]
            ft = _first_tag(sent)
            for a in animals:
                if a not in sent:
                    continue
                poss = re.search(re.escape(a) + (r" 's (?:own )?(\w+)" if d.lang == 'en' else r' ?的(\S{1,3})'), sent)
                if ft != a and not (poss and hum.match(poss.group(1))):
                    continue
                if ft == a:
                    # the clause about the animal runs to the next other tag ("@mare nudges @teo 's hand": the hand is Teo's)
                    nxt = [x for x in re.finditer(r'@[A-Za-z0-9_]+', sent) if x.group(0) != a and x.start() > sent.find(a)]
                    hm = hum.search(sent, 0, nxt[0].start() if nxt else len(sent))
                else:
                    hm = hum.search(sent, poss.start(), poss.end() + 1)

                if hm:
                    n, label = d.loc(s + hm.start())
                    o.add('L18', 'fix', n, 'L18', {'animal_swap': hm.group(0), 'who': a, 'block': label, 'at': s + hm.start()},
                          block=label, what=hm.group(0), who=a)


def c19(d, o):
    head = d.head()
    sound = ' '.join(d.t[b['s']:b['e']] for b in d.blocks_named('SOUND', 'SOUND1'))
    for n, sh in sorted(d.shots.items()):
        seg, off = d.sub_text(n, 'ACTION')
        if not seg:
            continue
        for m in rx('says', d.lang).finditer(seg):
            ls = max(seg.rfind('. ', 0, m.start()), seg.rfind('。', 0, m.start()), seg.rfind('ACTION', 0, m.start()), 0)
            pre = seg[ls:m.start()]
            if not rx('L19_vo', d.lang).search(pre):
                continue
            after = seg[m.end():m.end() + 240]
            mm = rx('L19_mouth', d.lang).search(after)
            why = _why('L19.says', o.ml) + ('; ' + _why('L19.mouth', o.ml, x=mm.group(0)) if mm else '')
            o.add('L19', 'fix', n, 'L19', {'vo_line': m.group(1), 'block': 'SHOT %d ACTION' % n, 'at': off + m.start()},
                  who=m.group(1), why=why)
    for n, r in sorted(d.rshots.items()):
        for ln in r.get('lines') or []:
            if not (isinstance(ln, dict) and ln.get('vo') and isinstance(ln.get('words'), str)):
                continue
            w = ln['words']
            miss = [x for x, src in (('the head', head), ('SOUND', sound)) if w not in src]
            if miss:
                o.add('L19', 'fix', n, 'L19.head', {'vo_line': ln.get('n'), 'lines_to_head': [ln.get('n')]},
                      n=ln.get('n'), what=_snip(w, 40), where=' and '.join(miss))
            i = d.t.find(w)
            while i >= 0:
                pre = d.m[max(0, i - 120):i]
                post = d.m[i + len(w):i + len(w) + 160]
                sm = rx('says', d.lang).search(pre + '{')
                mm = rx('L19_mouth', d.lang).search(post)
                if sm or mm:
                    why = _why('L19.says', o.ml) if sm else _why('L19.mouth', o.ml, x=mm.group(0))
                    o.add('L19', 'fix', n, 'L19', {'vo_line': ln.get('n'), 'at': i}, who=ln.get('who'), why=why)
                    break
                i = d.t.find(w, i + 1)


def _count_of(d, tag):
    p = (d.R.get('people') or {}).get(tag) if d.R else None
    c = p.get('count') if isinstance(p, dict) else None
    return c if isinstance(c, int) and c > 0 else 1


def c20(d, o):
    if not d.R or not isinstance(d.R.get('people'), dict):
        return
    present = set()
    have_present = False
    for r in d.rshots.values():
        if isinstance(r.get('present'), list):
            have_present = True
            present |= set(r['present'])
    ppl = d.R['people']
    # a far figure counts in "Exactly N people" though the plan places no one there
    tags = [t for t in ppl if (ppl[t] or {}).get('kind', 'person') in ('person', 'group') and
            (not have_present or t in present or (ppl[t] or {}).get('far'))]
    expected = sum(_count_of(d, t) for t in tags)
    locks = d.block('LOCKS')
    if not locks:
        return
    seg = d.m[locks['s']:locks['e']]
    nums = words('number')
    m = rx('L20_count', d.lang).search(seg)
    m1 = rx('L20_one', d.lang).search(seg)
    if m:
        raw = m.group(1)
        got = int(raw) if raw.isdigit() else nums.get(raw.lower(), nums.get(raw))
        listed = m.group(2)
    elif m1:
        got, listed = 1, m1.group(1)
    else:
        return
    if got is not None and got != expected:
        o.add('L20', 'fix', None, 'L20', {'set_count': expected, 'groups': [t for t in tags if _count_of(d, t) > 1],
                                          'block': 'LOCKS', 'at': locks['s'] + (m or m1).start()},
              what=_snip((m or m1).group(0), 60), m=expected,
              list=', '.join('%s×%d' % (t, _count_of(d, t)) if _count_of(d, t) > 1 else t for t in tags))
    for t in tags:
        if (ppl[t] or {}).get('kind') == 'group' and t not in listed:
            o.add('L20', 'fix', None, 'L20.group', {'set_count': expected, 'groups': [t], 'block': 'LOCKS'}, who=t)


def c21(d, o):
    if not d.R:
        return
    endp = ((d.R.get('end_state') or {}).get('props') or {}) if isinstance(d.R.get('end_state'), dict) else {}
    hand_places = set(words('hand_places'))

    def names(pr):
        nm = pr.get('name')
        out = [_txt(nm, d.lang)] if nm else []
        # the prop's names in both languages from resolved v2 (the English key alone never matched a
        # Chinese prompt, so L21 fired in English builds only)
        out += [x for x in pr.get('names') or [] if isinstance(x, str)]
        key = pr.get('key') or ''
        out += [key.replace('_', ' ')]
        return sorted({x for x in out if x and len(x) >= 2}, key=len, reverse=True)

    in_hand = [rx('L21_in_hand', d.lang)] + ([rx('L21_in_hand_402', d.lang)] if 'L21_in_hand_402' in lib()['rx'] else [])

    def check(span_s, span_e, props, n):
        seg = d.m[span_s:span_e]
        hits = sorted({(m.start(), m.end(), m.group(1)) for r_ in in_hand for m in r_.finditer(seg)})
        for ms, me, who in hits:
            stops = ('.', '。', '\n', ';', '；')
            ss = max(seg.rfind(c, 0, ms) for c in stops) + 1
            if d.lang == 'zh':
                # a Chinese clause names the prop after the hand ("@noor 手里的信封"): the whole sentence counts
                ends = [i for i in (seg.find(c, me) for c in stops) if i >= 0]
                sent = seg[ss:min(ends) if ends else len(seg)]
            else:
                sent = seg[ss:me]
            for pr in props:
                if not any(x and x in sent for x in names(pr)):
                    continue
                where = pr.get('where')
                holder = pr.get('holder')
                if where and where not in hand_places and pr.get('where_start') in hand_places:
                    where = None    # in a hand at the shot's start, put down during it (a hand claim holds)
                if who in (pr.get('holders') or []):
                    continue
                if where and where not in hand_places and (where in sent or where.strip('在 ') in sent):
                    continue    # the sentence says the state's own place ("on @ilse's hand", worn): no contradiction    # a state row of this window puts it in that hand (a hand-over at its own second)
                if (where and where not in hand_places) or (holder and holder != who):
                    _, label = d.loc(span_s + ms)
                    place = where if where and where not in hand_places else (holder or '')
                    nm_ = next((x for x in names(pr) if x in sent), names(pr)[0])
                    o.add('L21', 'fix', n, 'L21', {'prop_place': {'key': pr.get('key'), 'holder': holder, 'where': where},
                                                    'block': label, 'at': span_s + ms},
                          block=label, what=_snip(sent[-60:], 60), prop=nm_, who=who, where=place)
                    break

    for n, r in sorted(d.rshots.items()):
        sh = d.shots.get(n)
        props = [p for p in r.get('props') or [] if isinstance(p, dict)]
        if sh and props:
            check(sh['s'], sh['e'], props, n)
    locks = d.block('LOCKS')
    if locks and endp:
        props = []
        for k, v in endp.items():
            if isinstance(v, dict):
                pv = dict(v)
                pv.setdefault('key', k)
                props.append(pv)
        check(locks['s'], locks['e'], props, None)


def c22(d, o):
    tol = 0.25
    sec = rx('L22_second', d.lang)
    for n, sh in sorted(d.shots.items()):
        r = d.rshots.get(n) or {}
        ts, te = sh['ts'], sh['te']
        if _num(r.get('ts')) and _num(r.get('te')):
            ts, te = r['ts'], r['te']
        evs = [ev['t'] for ev in r.get('events') or [] if isinstance(ev, dict) and _num(ev.get('t'))]
        for ln in r.get('lines') or []:
            if isinstance(ln, dict):
                evs += [x for x in (ln.get('a'), ln.get('b')) if _num(x)]
        have_ev = 'events' in r
        spans = []
        for sub in ('CAMERA', 'FOCUS', 'MOVE'):
            s = d.sub(n, sub)
            if s:
                spans.append((sub, s[1], s[2]))
        # the whole ACTION sub-block is read (the do, the acting cue, the leak, turn and lands, the
        # line windows); 4.0 read the do only when resolved had no do_final, so ACTION was never read
        act = d.sub(n, 'ACTION')
        if act:
            spans.append(('ACTION', act[1], act[2]))
        elif sh.get('do'):
            spans.append(('ACTION', sh['do'][0], sh['do'][1]))
        for sub, s, e in spans:
            # a MOVE line names the seconds of a move that spans several shots ("0.5–4.5 s: ... and
            # stops there at 4.5 s"); a second inside the span of a move written in this shot's MOVE is in its place
            spans_mv = []
            if sub == 'MOVE':
                for mm in re.finditer(r'(\d{1,3}(?:\.\d+)?)\s?[–-]\s?(\d{1,3}(?:\.\d+)?)\s?(?:s\b|秒)', d.m[s:e]):
                    spans_mv.append((float(mm.group(1)), float(mm.group(2))))
            for m in sec.finditer(d.m, s, e):
                t = float(m.group(1))
                if t > 600:
                    continue
                if any(a - tol <= t <= b + tol for a, b in spans_mv):
                    continue
                if t < ts - tol or t > te + tol:
                    o.add('L22', 'fix', n, 'L22.window', {'rewrite_seconds': [[t, None]], 'block': 'SHOT %d %s' % (n, sub), 'at': m.start()},
                          block=sub, t=_fmt_t(t), ts=_fmt_t(ts), te=_fmt_t(te))
                elif have_ev and sub in ('CAMERA', 'FOCUS') and not any(abs(t - x) <= tol for x in evs + [ts, te]):
                    o.add('L22', 'fix', n, 'L22.nomatch', {'rewrite_seconds': [[t, None]], 'block': 'SHOT %d %s' % (n, sub), 'at': m.start()},
                          block=sub, t=_fmt_t(t))
    # the LINES ledger against resolved line windows
    if d.ledger and d.rshots:
        by_n = {}
        for k, r in d.rshots.items():
            for ln in r.get('lines') or []:
                if isinstance(ln, dict) and ln.get('n') is not None:
                    by_n[ln['n']] = (k, ln)
        for row in d.ledger:
            if row['n'] not in by_n:
                continue
            k, ln = by_n[row['n']]
            bad = []
            if _num(ln.get('a')) and abs(row['a'] - ln['a']) > tol:
                bad.append('from %s s' % _fmt_t(ln['a']))
            if row['shot'] is not None and row['shot'] != k:
                bad.append('shot %d' % k)
            if bad:
                o.add('L22', 'fix', k, 'L22.ledger', {'rewrite_seconds': [[row['a'], ln.get('a')]], 'block': 'LINES', 'at': row['s']},
                      n=row['n'], what='from %s s / shot %s' % (_fmt_t(row['a']), row['shot']), why=', '.join(bad))


def c23(d, o):
    checks = (d.R or {}).get('checks') if d.R else None
    if not isinstance(checks, list):
        return
    nshots = len(d.rshots) or len(d.shots)
    last = d.rshots.get(nshots) or {}
    for c in checks:
        if isinstance(c, dict):
            code, msg, shot = str(c.get('code') or ''), str(c.get('msg') or ''), c.get('shot')
        else:
            msg = str(c)
            mm = re.search(r'\b(F-[A-Z\-]+)', msg)
            code, shot = (mm.group(1) if mm else ''), None
            sm = re.search(r'\bshot (\d+)', msg)
            shot = int(sm.group(1)) if sm else None
        why = None
        if code == 'F-SHOTS':
            mm = re.search(r'(\d+) shots or fewer', msg)
            if mm and int(mm.group(1)) >= nshots:
                why = 'it asks for %s shots or fewer and the clip has %d' % (mm.group(1), nshots)
        elif code == 'F-SEEN' and re.search(r'\blast image\b', msg) and all(
                x.strip().startswith('@') for x in (re.search(r'\blast image \(([^)]*)\)', msg) or re.match('()', '')).group(1).split(',')
                if x.strip()):
            # only the last-image check, and only when it lists people (a thing in the end image is not in
            # `order`/`sees`; the hands and speaker checks are about other shots)
            pres = set(last.get('present') or [])
            frame = set(last.get('order') or []) | set((last.get('sees') or {}).keys() if isinstance(last.get('sees'), dict) else [])
            if pres and pres <= frame:
                why = 'everyone present (%s) is already in the last frame' % ', '.join(sorted(pres))
        elif code == 'F-PEAK' and shot and shot in d.rshots:
            r = d.rshots[shot]
            if ('peak' in r or 'key' in r) and not (r.get('peak') or r.get('key') is True):
                why = 'shot %d is neither peak nor key: true' % shot
        elif code == 'F-SEES' and shot and shot in d.rshots:
            sees = d.rshots[shot].get('sees') if isinstance(d.rshots[shot].get('sees'), dict) else {}
            mm = re.search(r"does not see (@[A-Za-z0-9_]+)'?s? face", msg)
            if mm and sees.get(mm.group(1)) in ('front', 'three_quarter'):
                why = 'it says the set-up does not see %s\'s face, but sees = %s' % (mm.group(1), sees.get(mm.group(1)))
        if why:
            o.add('L23', 'error', shot, 'L23', {'engine_bug': code}, check=code, why=why)


def c24(d, o):
    R = d.R or {}
    refs, have = R.get('references'), R.get('have')
    assets = R.get('assets') if isinstance(R.get('assets'), list) else []
    named = set()
    stats = re.compile(r'\b\d+ of \d+\b|\bheld \d|\bwords held\b|\btakes?\b[^.;]{0,20}\d+ ?/ ?\d+')
    for a in assets:
        tag = a.get('tag') if isinstance(a, dict) else (_first_tag(a) if isinstance(a, str) else None)
        text = _txt(a.get('text'), 'en') if isinstance(a, dict) else (a if isinstance(a, str) else '')
        if tag:
            named.add(tag)
        sm = stats.search(text or '')
        if sm:
            o.add('L24', 'fix', None, 'L24.stats', {'clean_asset_text': tag}, who=tag or '?', what=sm.group(0))
    if isinstance(refs, list) and isinstance(have, list):
        for tag in refs:
            if tag not in have and tag not in named:
                o.add('L24', 'fix', None, 'L24.missing', {'emit_asset': tag}, who=tag)


def c25(d, o):
    refs = d.block('REFERENCES')
    if not refs:
        return
    if rx('ref_place', d.lang).search(d.t, refs['s'], refs['e']):
        return
    R = d.R or {}
    if isinstance(R.get('references'), list) and any(isinstance(x, str) and x.endswith(('card', '_card')) for x in R['references']):
        return
    m = rx('L25_card', d.lang).search(d.m, refs['e'])
    if m:
        n, label = d.loc(m.start())
        o.add('L25', 'fix', n, 'L25', {'drop_card_words': True, 'emit_asset': 'card', 'block': label, 'at': m.start()},
              what=_snip(d.t[max(0, m.start() - 20):m.end() + 20], 50))


def _is_cold(d):
    if d.R and (d.R.get('cold') or (isinstance(d.R.get('place'), dict) and d.R['place'].get('cold'))):
        return True
    for b in d.blocks_named('WEATHER', 'PLACE', 'TASK', 'GOAL', 'LIGHT'):
        if rx('L26c_cold', d.lang).search(d.m, b['s'], b['e']):
            return True
    for n in d.shots:
        seg, _ = d.sub_text(n, 'WEATHER')
        if seg and rx('L26c_cold', d.lang).search(seg):
            return True
    return False


def c26(d, o):
    R = lib()['replace']
    lang = d.lang
    groups = {}
    for sub, key in (('L26a', 'L26a'), ('L26b', 'L26b')):
        for m in rx(key, lang).finditer(d.m):
            groups.setdefault((sub,) + d.loc(m.start()), []).append(m)
    if not _is_cold(d):
        for m in rx('L26c', lang).finditer(d.m):
            groups.setdefault(('L26c',) + d.loc(m.start()), []).append(m)
    ref_blocks = d.blocks_named('REFERENCES', 'REFERENCE DETAIL', 'STATES', 'LOCKS')
    for b in ref_blocks:
        for m in rx('L26d', lang).finditer(d.m, b['s'], b['e']):
            ctx = d.m[max(b['s'], m.start() - 40):m.end() + 40]
            if 'old flat line' in ctx or '旧的平线' in ctx:
                continue
            groups.setdefault(('L26d',) + d.loc(m.start()), []).append(m)
    for (sub, n, label), ms in sorted(groups.items(), key=lambda x: x[1][0].start()):
        m = ms[0]
        what = m.group(0)
        if sub == 'L26d':
            w = what.lower()
            rk = 'L26d.nose' if ('nose' in w or '鼻' in w) else ('L26d.bruise' if ('bruis' in w or '淤青' in w) else 'L26d.scar')
            repl = R[rk][lang]
            line_s = d.t.rfind('\n', 0, m.start()) + 1
            who = _first_tag(d.t[line_s:m.start()])
            o.add('L26', 'fix', n, 'L26d', {'replace': [what, repl], 'rule': 'L26d', 'block': label, 'at': m.start(),
                                            'field': 'bible ref/costume/anatomy', 'who': who},
                  block=label, what=_snip(d.t[m.start():m.end() + 25], 40), repl=repl, who=(' of ' + who) if who else '')
        else:
            repl = R[sub][lang]
            allw = []
            for x in ms:
                if x.group(0) not in allw:
                    allw.append(x.group(0))
            o.add('L26', 'fix', n, sub, {'replace': [what, repl], 'all': allw[:6], 'rule': sub, 'block': label, 'at': m.start()},
                  block=label, what=', '.join(allw[:3]), field=d.field(label))


def _place_text(d):
    parts = []
    for b in d.blocks_named('PLACE', 'TASK', 'GOAL', 'WHERE EVERYONE IS'):
        parts.append(d.m[b['s']:b['e']])
    refs = d.block('REFERENCES')
    if refs:
        for m in rx('ref_place', d.lang).finditer(d.t, refs['s'], refs['e']):
            le = d.t.find('\n', m.start(), refs['e'])
            parts.append(d.m[m.start():le if le >= 0 else refs['e']])
    return ' '.join(parts)


def c27(d, o):
    place = _place_text(d)
    trees = rx('L27_trees', d.lang).search(place)
    sea = rx('L27_sea', d.lang).search(place)
    debris = 'spray' if sea else ('grass_seed' if rx('L27_grass', d.lang).search(place) else
                                  ('snow' if rx('L27_snow', d.lang).search(place) else 'dust'))
    spans = [(b['s'], b['e']) for b in d.blocks_named('WEATHER')]
    for n in d.shots:
        s = d.sub(n, 'WEATHER')
        if s:
            spans.append((s[1], s[2]))
    dn = lib()['debris'][debris][d.lang]
    for s, e in spans:
        if not trees:
            m = rx('L27_leaves', d.lang).search(d.m, s, e)
            if m:
                n, label = d.loc(m.start())
                o.add('L27', 'fix', n, 'L27.leaves', {'weather_debris': debris, 'block': label, 'at': m.start()},
                      block=label, what=m.group(0), debris=dn)
        if sea:
            m = rx('L27_grit', d.lang).search(d.m, s, e)
            if m:
                n, label = d.loc(m.start())
                o.add('L27', 'fix', n, 'L27.grit', {'weather_debris': 'spray', 'block': label, 'at': m.start()},
                      block=label, what=m.group(0))
        for m in rx('L27_cloth', d.lang).finditer(d.m, s, e):
            n, label = d.loc(m.start())
            o.add('L27', 'fix', n, 'L27.cloth', {'drop_clause': m.group(0), 'block': label, 'at': m.start()},
                  block=label, what=_snip(m.group(0), 50))


def _nobody_prompt(d):
    refs = d.block('REFERENCES')
    if not refs or d.R and d.people:
        return False
    if rx('ref_person', d.lang).search(d.t, refs['s'], refs['e']) or rx('ref_group', d.lang).search(d.t, refs['s'], refs['e']):
        return False
    if any(_speakers_text(d, n) for n in d.shots):
        return False
    return True


def c28(d, o):
    pw = rx('L28_person', d.lang)
    if _nobody_prompt(d):
        for b in d.blocks:
            if b['name'].upper() in ('REFERENCES',):
                continue
            if b['shot'] is not None:
                spans = [(k, cs, se) for k, (ss, cs, se) in d.shots[b['shot']]['subs'].items() if k not in ('HEAD',)]
            else:
                spans = [(b['name'], b['s'], b['e'])]
            for k, s, e in spans:
                if k == 'ACTION':
                    s2 = d.shots[b['shot']]['do']
                    if s2:
                        s = s2[1]
                ms = list(pw.finditer(d.m, s, e))
                if ms:
                    n, label = d.loc(ms[0].start())
                    ws = []
                    for x in ms:
                        if x.group(0) not in ws:
                            ws.append(x.group(0))
                    o.add('L28', 'fix', n, 'L28', {'nobody_profile': label, 'block': label, 'at': ms[0].start()},
                          block=label, what=', '.join(ws[:5]))
        return
    for n, r in sorted(d.rshots.items()):
        if not (isinstance(r.get('present'), list) and not r['present']):
            continue
        for k in ('FRAME', 'VIEW', 'LIGHT', 'WEATHER', 'CAMERA', 'FOCUS'):
            s = d.sub(n, k)
            if not s:
                continue
            ms = list(pw.finditer(d.m, s[1], s[2]))
            if ms:
                o.add('L28', 'fix', n, 'L28', {'nobody_profile': 'SHOT %d %s' % (n, k), 'block': 'SHOT %d %s' % (n, k), 'at': ms[0].start()},
                      block='SHOT %d %s' % (n, k), what=', '.join(sorted({x.group(0) for x in ms})[:5]))


def _heights(d, seg):
    out = set()
    hz = words('heights_zh')
    for m in rx('L29_height', d.lang).finditer(seg):
        g = m.group(1)
        if g is None:
            out.add('above')
        else:
            out.add(hz.get(g, g))
    return out


def c29(d, o):
    for n, sh in sorted(d.shots.items()):
        fr, foff = d.sub_text(n, 'FRAME')
        ca, _ = d.sub_text(n, 'CAMERA')
        h1, h2 = _heights(d, fr), _heights(d, ca)
        if h1 and h2 and not (h1 & h2):
            o.add('L29', 'fix', n, 'L29.height', {'height': sorted(h2)[0], 'block': 'SHOT %d FRAME' % n},
                  h1='/'.join(sorted(h1)), h2='/'.join(sorted(h2)))
        fm = rx('L29_floor', d.lang).search(fr) if fr else None
        if fm:
            do = d.do_text(n)
            gm = rx('L29_ground', d.lang).search(do)
            if gm:
                o.add('L29', 'fix', n, 'L29.floor', {'drop_clause': fm.group(0), 'exclude_angle': 'low_under', 'block': 'SHOT %d FRAME' % n,
                                                      'at': foff + fm.start()},
                      what=fm.group(0), why=_snip(do[max(0, gm.start() - 20):gm.end() + 20], 50))


def c30(d, o):
    base = None
    for b in d.blocks_named('PHYSICS'):
        base = rx('L30_base', d.lang).search(d.m, b['s'], b['e']) or base
    if base:
        floaters = []
        if d.R and isinstance(d.R.get('people'), dict):
            floaters = [t for t, p in d.R['people'].items() if isinstance(p, dict) and p.get('floats')]
        if not floaters:
            for fm in rx('L30_float', d.lang).finditer(d.m):
                t = fm.group(1)
                if t in d.people and t not in floaters:
                    floaters.append(t)
        if floaters:
            o.add('L30', 'fix', None, 'L30.float', {'physics_float': floaters, 'block': 'PHYSICS', 'at': base.start()},
                  what=base.group(0), who=', '.join(floaters))
    hit, many = rx('L30_hit', d.lang), rx('L30_many', d.lang)
    dos = {n: d.do_text(n) for n in d.shots}

    def blows(do):      # one blow per sentence that names one ("slaps him: his palm strikes her cheek" is one blow)
        # a clause after a semicolon is its own exchange ("throws a hook at her temple; she drops
        # under it and drives the helmet into his ribs" is two contacts, as the engine's blow count reads it)
        return sum(1 for s in _sentences_str(do, d.lang) for c in re.split(r'[;；]', s) if hit.search(c))

    total = sum(blows(x) for x in dos.values())
    anymany = any(many.search(x) for x in dos.values())
    for b in d.blocks:
        lm = rx('L30_law', d.lang).search(d.m, b['s'], b['e'])
        if lm and total == 1 and not anymany:
            n, label = d.loc(lm.start())
            o.add('L30', 'fix', n, 'L30.fight', {'contacts': total, 'drop_clause': 'fight law', 'block': label, 'at': lm.start()},
                  block=label, what=_snip(lm.group(0), 40), n=total)
    for n, sh in sorted(d.shots.items()):
        seg, off = d.sub_text(n, 'ACTION')
        cm = rx('L30_contacts', d.lang).search(seg)
        if cm and int(cm.group(1)) >= 2:
            do = dos.get(n, '')
            k = blows(do)
            if k == 1 and not many.search(do):
                o.add('L30', 'fix', n, 'L30.fight', {'contacts': max(k, 1), 'block': 'SHOT %d ACTION' % n, 'at': off + cm.start()},
                      block='SHOT %d ACTION' % n, what=_snip(cm.group(0), 40), n=k)


def c31(d, o):
    for n, sh in sorted(d.shots.items()):
        seg, off = d.sub_text(n, 'FOCUS')
        if not seg:
            continue
        m = rx('L31_focus_lift', d.lang).search(seg)
        if not m:
            continue
        do = d.do_text(n)
        nl = rx('L31_not_lift', d.lang).search(do)
        if nl:
            why = _why('L31.not', o.ml, x=_snip(nl.group(0), 30))
        elif not rx('L31_lift', d.lang).search(do):
            why = _why('L31.nolift', o.ml)
        else:
            continue
        o.add('L31', 'fix', n, 'L31', {'focus_verb': 'from_do', 'block': 'SHOT %d FOCUS' % n, 'at': off + m.start()},
              what=_snip(m.group(0), 40), why=why)


def c32(d, o, skip_shots=()):
    plan = (d.R or {}).get('plan') if d.R else None
    marks = (plan or {}).get('marks') if isinstance(plan, dict) else None
    if not isinstance(marks, dict):
        return
    for n, r in sorted(d.rshots.items()):
        if n in skip_shots or not isinstance(r.get('marks_in_view'), list):
            continue
        inview = {x[0] for x in r['marks_in_view'] if isinstance(x, (list, tuple)) and x}
        # the mark behind a face is in the picture (B-VIEW's lenient reading), even when its middle
        # is outside the field
        inview |= {v for v in (r.get('behind') or {}).values() if isinstance(v, str)}
        held = r.get('held_by')
        for key, mk in marks.items():
            if key in inview or not isinstance(mk, dict):
                continue
            name = _txt({'en': mk.get('en'), 'zh': mk.get('zh')}, d.lang)
            if not name:
                continue
            # FRAME and VIEW claim what is in the picture; LIGHT may name a source outside the frame and CAMERA names
            # where the camera stands (the blocking module's B-VIEW judges those by geometry)
            for sub in ('FRAME', 'VIEW'):
                s = d.sub(n, sub)
                if not s:
                    continue
                e = s[2]
                if sub == 'VIEW':
                    # the set-up's own near foreground ("... soft and dark along the right edge, close to the lens") stands
                    # at the lens by design (B-VIEW skips it too)
                    seg_v = d.m[s[1]:s[2]]
                    fgm = re.search(r'[;；]?[^;；]*(?:close to the lens|贴近镜头|the nearest thing in the frame|是画面里最近的东西)', seg_v)
                    if fgm and name in fgm.group(0):
                        continue
                if sub == 'FRAME':
                    # the WHERE clause places people by the plan's own words (an
                    # entry door, the mark beside them) even off the field; like B-VIEW, L32 reads FRAME up to WHERE
                    w = max(d.m.find('WHERE:', s[1], s[2]), d.m.find('WHERE：', s[1], s[2]))
                    if w >= 0:
                        e = w
                i = d.m.find(name, s[1], e)
                while sub == 'FRAME' and i >= 0:
                    # the set-up's own near foreground in FRAME ("past the top of the brick parapet: its soft
                    # dark shape fills the right third close to the lens") stands at the lens by design, as in VIEW
                    a_ = max(d.m.rfind(';', s[1], i), d.m.rfind('；', s[1], i), s[1])
                    z_ = [x for x in (d.m.find(';', i, e), d.m.find('；', i, e)) if x >= 0]
                    if not re.search(r'close to the lens|贴近镜头|in the near foreground|最近的前景', d.m[a_:min(z_) if z_ else e]):     # 4.0.2 W words
                        break
                    i = d.m.find(name, i + len(name), e)
                if i >= 0:
                    o.add('L32', 'fix', n, 'L32', {'exclude_setup': r.get('setup'), 'drop_mark': key, 'block': 'SHOT %d %s' % (n, sub), 'at': i},
                          block=sub, mark=key, what=_snip(name, 40), setup=r.get('setup') or '?')
                    break
            else:
                if held and isinstance(held, str) and name and name in held and r.get('held_by_kind') in ('thing', 'landmark'):
                    o.add('L32', 'fix', n, 'L32', {'exclude_setup': r.get('setup'), 'drop_mark': key}, block='held_by', mark=key,
                          what=_snip(name, 40), setup=r.get('setup') or '?')


def c33(d, o):
    head = d.head()
    refs = d.block('REFERENCES')
    if refs:
        rt = _tok(d.t[refs['s']:refs['e']])
        if rt > 2000:
            o.add('L33', 'error', None, 'L33.refs', {'field': 'bible anchor', 'block': 'REFERENCES'}, tok=int(rt))
    if d.shots:
        ht = _tok(head)
        if ht > 2000:
            o.add('L33', 'check', None, 'L33.head', {'compact_rows': True}, tok=int(ht))
    lines = []
    for r in d.rshots.values():
        for ln in r.get('lines') or []:
            if isinstance(ln, dict) and isinstance(ln.get('words'), str) and ln['words'].strip():
                lines.append((ln.get('n'), ln['words'].strip()))
    if not lines:
        seen = set()
        for n in sorted(d.shots):
            sh = d.shots[n]
            for m in rx('line_brace').finditer(d.t, sh['s'], sh['e']):
                w = m.group(1).strip()
                if w and w not in seen and not re.fullmatch(r'[a-z][a-z0-9_]*', w):
                    seen.add(w)
                    lines.append((None, w))
    for ln_n, w in lines:
        i = d.t.find(w)
        if i < 0:
            continue
        end = i + len(w)
        n, label = d.loc(i)
        if i >= len(head):
            o.add('L33', 'fix', n, 'L33.line', {'lines_to_head': [ln_n if ln_n is not None else w], 'block': label, 'at': i},
                  what=_snip(w, 40), tok=int(_tok(d.t[:end])), where=label)
        elif _tok(d.t[:end]) > 2000:
            o.add('L33', 'fix', n, 'L33.late', {'lines_to_head': [ln_n if ln_n is not None else w], 'compact_rows': True,
                                                 'block': label, 'at': i},
                  what=_snip(w, 40), tok=int(_tok(d.t[:end])))


def c36(d, o, prev):
    if not (d.R and isinstance(prev, dict)):
        return
    p_sh, c_sh = _rshots(prev), d.rshots
    p_plan = (prev.get('plan') or {}).get('setups') if isinstance(prev.get('plan'), dict) else None
    c_plan = (d.R.get('plan') or {}).get('setups') if isinstance(d.R.get('plan'), dict) else None
    if not isinstance(p_plan, dict) or not isinstance(c_plan, dict):
        return

    def h(x):
        return hashlib.md5(json.dumps(x, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()

    for n, r in sorted(c_sh.items()):
        p = p_sh.get(n)
        if not p or not r.get('sig') or r.get('sig') != p.get('sig') or r.get('setup') != p.get('setup'):
            continue
        su = r.get('setup')
        if su in p_plan and su in c_plan and h(p_plan[su]) != h(c_plan[su]):
            o.add('L36', 'fix', n, 'L36', {'resolve_fresh': n}, setup=su)


def _diegetic_text(d):
    """The words of the things that really stand in the place: the REFERENCES lines, the plan's marks and spots."""
    out = []
    for name in ('REFERENCES', 'REFERENCE DETAIL'):
        b = d.block(name)
        if b:
            out.append(d.t[b['s']:b['e']])
    plan = (d.R or {}).get('plan') if d.R else None
    if isinstance(plan, dict):
        for key in ('marks', 'spots'):
            for mk in (plan.get(key) or {}).values():
                if isinstance(mk, dict):
                    out += [str(mk.get('en') or ''), str(mk.get('zh') or '')]
    return '\n'.join(out).lower()


_HEADERS = re.compile(r'(?m)^(?:SHOT \d+[^\n—]*|[A-Z][A-Z0-9&/\-]*(?: [A-Z][A-Z0-9&/\-]*)*)(?=\s*(?:\(|（|—|——|$))')


def bird_crane(ctx_b, ctx_a):
    """2.2.0: "crane" as a bird or an ornament ("the gold crane inlay", "a paper crane", "the crane's neck")."""
    return bool(re.search(r'\b(?:gold(?:en)?|paper|origami|painted|carved|lacquered|white|red-crowned|silver|jade|bronze|brass|'
                          r'wooden|embroidered|inlaid|flying|nesting|grey|standing)\s+$', ctx_b, re.I) or
                re.match(r"(?:'s)?\s+(?:inlay|motif|pattern|emblem|figure|carving|feathers?|print|crest|wings?|neck|beak|on the lid)\b",
                         ctx_a, re.I))


def c37(d, o):
    """4.0.2 L37 DRAWABLE: a device, crew or production noun outside the spoken lines, the quotes, the
    @tags and the block headers; one that names a thing of the place (REFERENCES, the plan's marks) passes."""
    masked = _HEADERS.sub(lambda m: ' ' * len(m.group(0)), d.m)
    masked = re.sub(r'@[A-Za-z0-9_]+', lambda m: ' ' * len(m.group(0)), masked)
    dieg = None
    seen = set()
    for key in ('L37_device', 'L37_prod'):
        for m in rx(key, d.lang).finditer(masked):
            w = m.group(0)
            if key == 'L37_device':
                if dieg is None:
                    dieg = _diegetic_text(d)
                if w.lower() in dieg:
                    continue
                if w.lower().startswith('lens') and re.search(r'glasses|spectacles|goggles|monocle|eyewear|\bframes?\b|contact',
                                                              masked[max(0, m.start() - 60):m.end() + 30], re.I):
                    continue    # the lenses of a pair of glasses are a thing the person wears
                if w.lower().startswith('crane') and bird_crane(masked[max(0, m.start() - 30):m.start()], masked[m.end():m.end() + 30]):
                    continue    # 2.2.0: a crane that is a bird or an ornament (the gold crane inlay), never the film's crane
            n, label = d.loc(m.start())
            if (label, w.lower()) in seen:
                continue
            seen.add((label, w.lower()))
            o.add('L37', 'check', n, 'L37', {'block': label, 'at': m.start(), 'word': w},
                  block=label, what=_snip(d.t[max(0, m.start() - 25):m.end() + 25], 70))


def c38(d, o):
    """4.0.2 L38 SILENCE: a silence word in an action, a sound line or the task invites a music score."""
    seen = set()
    spans = []
    for n, sh in d.shots.items():
        for sub in ('ACTION', 'SOUND'):
            s = sh['subs'].get(sub)
            if s:
                spans.append((s[1], s[2]))
    for name in ('TASK', 'SOUND', 'WHO PLAYS WHAT'):
        b = d.block(name)
        if b:
            spans.append((b['s'], b['e']))
    for s, e in spans:
        for m in rx('L38_silence', d.lang).finditer(d.m, s, e):
            n, label = d.loc(m.start())
            if (label, m.group(0).lower()) in seen:
                continue
            seen.add((label, m.group(0).lower()))
            o.add('L38', 'check', n, 'L38', {'block': label, 'at': m.start(), 'word': m.group(0)},
                  block=label, what=_snip(d.t[max(0, m.start() - 25):m.end() + 25], 70))


def c39(d, o):
    """4.1.1 L39 GLUE: the engine's own text (quotes and lines masked) runs a tag or a word
    into the next seconds ("@herbert13秒", "@chief19 .5–20.5秒", "说话11.3–11.8秒："): a template lost its sentence end."""
    tags = set(d.people or {})
    hits = []
    for m in rx('L39_tag').finditer(d.m):
        if ('@' + m.group(1) + m.group(2)) in tags:
            continue        # a tag that really ends in a number
        if tags and ('@' + m.group(1)) not in tags:
            continue
        hits.append(m)
    hits += list(rx('L39_word', d.lang).finditer(d.m))
    for m in hits:
        n, label = d.loc(m.start())
        o.add('L39', 'error', n, 'L39', {'engine_bug': 'glue', 'block': label, 'at': m.start()},
              block=label, what=_snip(d.t[max(0, m.start() - 12):m.end() + 6], 40))


def c40(d, o):
    """4.1.2 L40 EMPTY START: a block label followed by a lone
    sentence end: an empty part of the block (the do words) kept its full stop."""
    for m in rx('L40_empty').finditer(d.t):
        n, label = d.loc(m.start())
        o.add('L40', 'error', n, 'L40', {'engine_bug': 'empty start', 'block': label, 'at': m.start()},
              block=label, what=_snip(d.t[m.start():m.end() + 24], 40))


CHECKS = [c01, c02, c03, c04, c05, c06, c07, c08, c09, c10, c11, c12, c13, c14, c15, c16, c17, c18, c19, c20, c21, c22,
          c23, c24, c25, c26, c27, c28, c29, c30, c31, c37, c38, c39, c40]


def _norm_hook(f):
    if not isinstance(f, dict):
        return None
    out = {'code': str(f.get('code') or 'HOOK'), 'severity': f.get('severity') if f.get('severity') in SEV_ORDER else 'check',
           'shot': f.get('shot') if isinstance(f.get('shot'), int) else None, 'msg': str(f.get('msg') or ''),
           'hint': f.get('hint') if isinstance(f.get('hint'), dict) else {}}
    return out


def lint(text, blocks=None, resolved=None, lang=None, prev=None, hooks=None, msg_lang='en', only=None):
    """Lint a built prompt. text: the prompt; blocks: [(name, text)] as rendered (or None: parsed from text);
    resolved: resolved.json v2 (or None: text-only checks); lang: 'zh'|'en' (None: detected);
    prev: the previous resolved.json of this bundle (L36); hooks: callables (text, blocks, resolved, lang) -> findings
    (the blocking module's B-* and the acting module's F-* checks); only: a set of codes to run (tests)."""
    d = Doc(text, blocks, lang, resolved)
    o = _Out(d, msg_lang if msg_lang in ('en', 'zh') else 'en')
    for fn in CHECKS:
        code = 'L' + fn.__name__[1:]
        if only and code not in only:
            continue
        fn(d, o)
    extra = []
    for hk in hooks or []:
        try:
            got = hk(text, blocks, resolved, d.lang) or []
        except Exception as e:   # a crashing hook must not pass the build silently
            got = [{'code': 'HOOK', 'severity': 'error', 'shot': None, 'msg': 'hook %s failed: %s' % (getattr(hk, '__name__', hk), e),
                    'hint': {'engine_bug': 'hook'}}]
        for f in got:
            nf = _norm_hook(f)
            if nf:
                extra.append(nf)
    bview = {f['shot'] for f in extra if f['code'] == 'B-VIEW' and f['shot'] is not None}
    if not only or 'L32' in only:
        c32(d, o, skip_shots=bview)
    if not only or 'L33' in only:
        c33(d, o)
    if not only or 'L36' in only:
        c36(d, o, prev)
    items = o.items + extra
    items.sort(key=lambda f: (f['shot'] if f['shot'] is not None else 0, f['code'], f['hint'].get('at', 0) if isinstance(f['hint'].get('at'), int) else 0,
                              SEV_ORDER.get(f['severity'], 3), f['msg']))
    return items


# ---------------------------------------------------------------- L34 and L35

def _lib_strings(node, path='', meta=None, tables=None, lang=None):
    meta = meta if meta is not None else set(words('meta_keys'))
    tables = tables if tables is not None else set(words('regex_tables'))
    if isinstance(node, dict):
        for k, v in node.items():
            if k in meta:
                continue
            p = path + '.' + k if path else k
            if not path and k in tables:
                continue
            yield from _lib_strings(v, p, meta, tables, k if k in ('en', 'zh') else lang)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _lib_strings(v, '%s[%d]' % (path, i), meta, tables, lang)
    elif isinstance(node, str):
        lang = lang or ('zh' if HAN.search(node) else 'en')
        if '\\b' in node or '(?:' in node or '\\s' in node:
            return
        yield path, lang, node


def lint_lib(lib_obj):
    """L34: L05 (grammar junk, including an empty slot before ':'), L08 (sound words in the zh swap tables, the lib's
    own zh strings tripping the swap tables) and L26 (brands, eye light, visible breath) over every lib string."""
    out = []

    def add(path, what, rule, hint):
        out.append({'code': 'L34', 'severity': 'error', 'shot': None, 'msg': _msg('L34', 'en', path=path, what=what, rule=rule),
                    'hint': dict(hint, rule=rule, path=path)})

    if not isinstance(lib_obj, dict):
        return out
    swaps = {}
    sound = words('sound_words_zh')
    for t in ('zh_swap_words', 'zh_swaps'):
        if isinstance(lib_obj.get(t), dict):
            for k, v in sorted(lib_obj[t].items()):
                swaps.setdefault(k, v)
                # a sound word (or a sound character) in a swap table turns a crunch into a squeak
                if _sound_words(k) or any(c in words('sound_chars_zh') for c in k) or any(w in k for w in sound):
                    add('%s.%s' % (t, k), '%s -> %s swaps a sound word' % (k, v), 'L08.swap_table', {'remove_swap': k})
    keys = sorted(swaps, key=len, reverse=True)
    exempt = words('lib_exempt')
    for path, lang, s in _lib_strings(lib_obj):
        masked = _mask(s)
        for rule, a, z, rep in _l05_hits(s, masked, lang):
            if rule in ('as_conj', 'as_verb'):
                continue
            add(path, _snip(s[max(0, a - 15):z + 15], 60), 'L05.' + rule, {'normalise': rep is not None})
        if re.search(r'\{[a-z_]+\}\s*[,，]\s*[:：]', s) or re.search(r'[,，]\s*[:：]', masked):
            add(path, _snip(s, 60), 'L05.empty_slot_colon', {'field': path})
        for key in ('L26a', 'L26b', 'L26c'):
            if any(path.startswith(x) for x in exempt.get(key, [])):
                continue
            m = rx(key, lang).search(masked)
            if m:
                add(path, m.group(0), key, {'replace': [m.group(0), lib()['replace'][key][lang]]})
        if lang == 'zh':
            for k in keys:
                if k in s:
                    add(path, '%s (swapped to %s on every build)' % (k, swaps[k]), 'L08.self_swap', {'replace': [k, swaps[k]]})
                    break
    return out


def lint_film(parts, lang=None, msg_lang='en'):
    """L35: shared references keep one order across the parts. parts: [(name, text)] in film order."""
    out = []
    orders = []
    for name, text in parts:
        lg = lang or detect_lang(text)
        d = Doc(text, None, lg)
        refs = d.block('REFERENCES')
        tags = []
        if refs:
            for m in rx('ref_tag_line').finditer(d.t, refs['s'], refs['e']):
                base = re.sub(r'_(?:wet|state\w*|v\d+)$', '', m.group(1))
                if base not in tags:
                    tags.append(base)
        orders.append((name, tags))
    if not orders:
        return out
    first_name, first = orders[0]
    for name, tags in orders[1:]:
        shared_first = [t for t in first if t in tags]
        shared_here = [t for t in tags if t in first]
        if shared_first != shared_here:
            out.append({'code': 'L35', 'severity': 'fix', 'shot': None,
                        'msg': _msg('L35', msg_lang, part=name, first=first_name, what=' '.join(shared_here), why=' '.join(shared_first)),
                        'hint': {'ref_order': shared_first, 'part': name, 'rule': 'L35'}})
    return out


# ---------------------------------------------------------------- CLI

def _safe_path(rel):
    """A corpus-relative path without Cyrillic: 'F1 · <name>' -> 'F1'; other Cyrillic segments are dropped."""
    out = []
    for seg in rel.split(os.sep):
        if CYR.search(seg):
            if ' · ' in seg and not CYR.search(seg.split(' · ')[0]):
                out.append(seg.split(' · ')[0])
            continue
        out.append(seg)
    return '/'.join(out)


def _row_key(f):
    rule = f['hint'].get('rule') or f['code']
    if f['code'] == 'L26':
        return rule
    return f['code']


def corpus(specs, tsv=None, samples=3, proto=None):
    """specs: [(NAME, GLOB)]; prints per check the files flagged per corpus and samples; writes a TSV."""
    names = []
    files = {}
    for n, g in specs:
        if n not in names:
            names.append(n)
        got = set(files.get(n, []))
        for one in g.split('|'):
            got |= {f for f in _glob.glob(one, recursive=True) if '/assets/' not in f}
        files[n] = sorted(got)
    counts, samp = {}, {}
    common = os.path.commonpath([os.path.dirname(f) for fl in files.values() for f in fl]) if any(files.values()) else ''
    roots = {}
    for n, fl in files.items():
        roots[n] = os.path.commonpath([os.path.dirname(f) for f in fl]) if fl else common
    for n, fl in files.items():
        for f in fl:
            with open(f, encoding='utf-8') as fh:
                text = fh.read()
            got = lint(text, None, None, detect_lang(text))
            keys = {}
            for x in got:
                keys.setdefault(_row_key(x), x)
            for k, x in keys.items():
                counts.setdefault(k, {}).setdefault(n, 0)
                counts[k][n] += 1
                lst = samp.setdefault(k, {}).setdefault(n, [])
                if len(lst) < samples and (not lst or lst[-1][0] != os.path.dirname(f)):
                    rel = _safe_path(os.path.relpath(f, roots[n]))
                    lst.append((os.path.dirname(f), '%s%s: %s' % (rel, (' shot %s' % x['shot']) if x['shot'] else '', _snip(x['msg'], 150))))
    pc = {}
    if proto and os.path.exists(proto):
        with open(proto, encoding='utf-8') as f:
            for line in f.read().splitlines()[1:]:
                cells = line.split('\t')
                if cells and cells[0].split():
                    pc[cells[0].split()[0]] = '/'.join(cells[1:])
    order = sorted(counts, key=lambda k: (k[:3], k))
    head = ['check', 'title'] + ['%s n=%d' % (n, len(files[n])) for n in names] + ['prototype AID/SH/DR/RP'] + ['samples %s' % n for n in names]
    rows = [head]
    for k in order:
        code = k[:3]
        title = lib()['codes'].get(code, {}).get('title', '')
        row = [k, title] + [str(counts[k].get(n, 0)) for n in names] + [pc.get(k, pc.get(code, '-') if k == code else '-')]
        row += [' ¦ '.join(s for _, s in samp.get(k, {}).get(n, [])) for n in names]
        rows.append(row)
    for code in sorted(lib()['codes']):
        if not any(k.startswith(code) for k in counts):
            rows.append([code, lib()['codes'][code]['title'] + ' (needs resolved.json v2 or several parts; 0 on text-only corpora)'
                         if 'prompt' not in lib()['codes'][code]['data'] else lib()['codes'][code]['title']]
                        + ['0'] * len(names) + [pc.get(code, '-')] + [''] * len(names))
    text = '\n'.join('\t'.join(c.replace('\t', ' ').replace('\n', ' ') for c in r) for r in rows) + '\n'
    if CYR.search(text):
        text = CYR.sub('?', text)
    if tsv:
        with open(tsv, 'w', encoding='utf-8') as f:
            f.write(text)
    for r in rows:
        print('\t'.join(r[:2 + len(names)]))
    return counts


def _main(argv):
    if len(argv) < 2 or argv[1] in ('-h', '--help'):
        print(__doc__)
        return 0
    cmd = argv[1]
    args = argv[2:]

    def opt(name, default=None):
        if name in args:
            i = args.index(name)
            v = args[i + 1] if i + 1 < len(args) else default
            del args[i:i + 2]
            return v
        return default

    def flag(name):
        if name in args:
            args.remove(name)
            return True
        return False

    if cmd == 'lint':
        res = opt('--resolved')
        lang = opt('--lang')
        js = flag('--json')
        with open(args[0], encoding='utf-8') as f:
            text = f.read()
        R = None
        if res:
            with open(res, encoding='utf-8') as f:
                R = json.load(f)
        got = lint(text, None, R, lang)
        if js:
            print(json.dumps(got, ensure_ascii=False, indent=1))
        else:
            for x in got:
                print('%-4s %-5s shot %-4s %s' % (x['code'], x['severity'], x['shot'] if x['shot'] is not None else '-', x['msg']))
            print('%d findings (%d error, %d fix, %d check)' % (len(got), sum(x['severity'] == 'error' for x in got),
                                                                sum(x['severity'] == 'fix' for x in got), sum(x['severity'] == 'check' for x in got)))
        return 1 if any(x['severity'] == 'error' for x in got) else 0
    if cmd == 'normalise':
        lang = opt('--lang')
        out = opt('--out')
        with open(args[0], encoding='utf-8') as f:
            text = f.read()
        new, edits = normalise(text, lang)
        for e in edits:
            print('%s at %d: %r -> %r' % (e['rule'], e['at'], e['before'], e['after']))
        if out:
            with open(out, 'w', encoding='utf-8') as f:
                f.write(new)
        print('%d edits' % len(edits))
        return 0
    if cmd == 'lib':
        path = args[0] if args else LIB40_PATH
        with open(path, encoding='utf-8') as f:
            L = json.load(f)
        if os.path.basename(path) == 'lib40.json':
            _overlay(L, 'lib40')
        got = lint_lib(L)
        for x in got:
            print('L34 %s' % x['msg'])
        print('%d findings' % len(got))
        return 1 if got else 0
    if cmd == 'corpus':
        tsv = opt('--tsv')
        samples = int(opt('--samples', '3'))
        proto = opt('--proto')
        specs = []
        for a in args:
            if '=' in a:
                n, g = a.split('=', 1)
                specs.append((n, g))
        corpus(specs, tsv, samples, proto)
        return 0
    print('unknown command: %s' % cmd)
    return 2


if __name__ == '__main__':
    sys.exit(_main(sys.argv))
