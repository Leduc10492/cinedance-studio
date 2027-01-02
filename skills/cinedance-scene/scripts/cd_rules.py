"""CineDance rules on top of the scene engine (1.2.0). Standard library only; never imports g40.py.

Four rules the engine did not carry, brought back from CineDance 0.11 without changing the engine's five-part format:

  style    the style anchor (STYLE PREFIX): one block printed first, verbatim, from the spec's `style_prefix`, else the
           bible's `style_prefix`, else the bible's `style`; with it the story paragraph drops its own look sentence
           (Quick keeps the site-specific look in STORY and per-shot light in SHOTS). See style-prefix.md.
  lens     the field-of-view library (camera-optics.md): the shot's view prints as its CineDance block on the first
           shot and on every shot whose view changes; never squeezed. The reading window is the engine's + 400
           (`budget` in lib_cd.json; a spec's `budget` wins).
  weak     the weak position words (spatial-blocking-continuity.md): CHECK CD-WEAK on the spec's own words; the
           engine's own position templates are rewritten through the words overlay (lib_cd.json `overlay`).
  lines    the dialogue timing (audio-dialogue.md): the clean-voice and one-second-quiet sentences in LINES; CHECK
           CD-LINE-FIT (a line runs past the clip), CD-LINE-GAP (under 1 s of quiet between lines), CD-LINE-CUT (a line
           runs past its shot's cut).

Switches in the spec: `cd_rules: false` turns all four off (the position-word rewrites of the words overlay stay);
`cd_lens: false` turns the lens blocks off alone.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
_L = None


def lib():
    global _L
    if _L is None:
        with open(os.path.join(HERE, 'lib_cd.json'), encoding='utf-8') as f:
            _L = json.load(f)
    return _L


def _spec(sc):
    return getattr(sc, 'spec', None) or {}


def on(sc, what=None):
    sp = _spec(sc)
    if sp.get('cd_rules') is False:
        return False
    if what and sp.get('cd_' + what) is False:
        return False
    return True


def _text(sc, v):
    if isinstance(v, dict):
        lang = getattr(sc, 'lang', 'zh')
        return (v.get(lang) or v.get('zh') or v.get('en') or '').strip()
    return v.strip() if isinstance(v, str) else ''


# ---------------------------------------------------------------- style

def style_source(sc):
    """(text, where) of the style anchor, or ('', '')."""
    if not on(sc, 'style'):
        return '', ''
    sp = _spec(sc)
    bible = getattr(sc, 'bible', None) or {}
    for where, v in (('spec style_prefix', sp.get('style_prefix')), ('bible style_prefix', bible.get('style_prefix')),
                     ('bible style', bible.get('style'))):
        t = _text(sc, v)
        if t:
            return t, where
    return '', ''


def style_text(sc):
    t, _ = style_source(sc)
    return t


def style_block(sc):
    """the anchor as printed: verbatim; the label `风格：` / `Style: ` added unless it opens on a clause label."""
    t = style_text(sc)
    if not t:
        return ''
    if _spec(sc).get('quick') is True and (_spec(sc).get('delivery') or {}).get('style_source'):
        return t
    lang = getattr(sc, 'lang', 'zh')
    if not re.search(r'[。.！!？?]$', t):
        t += '。' if lang == 'zh' else '.'
    if re.match(r'^(?:风格[：:]|Style\s*[：:])', t):
        return t
    return lib()['style']['label'][lang] + t


def style_findings(sc):
    """CHECKs on the style anchor's words (never blocking)."""
    if not on(sc, 'style'):
        return []
    S = lib()['style']
    t, where = style_source(sc)
    out = []
    if not t:
        out.append(('style', 'CD-STYLE', 'no style anchor: the prompt opens with the story. Set `style_prefix` (spec or bible) by '
                    'cinedance-compiler/references/style-prefix.md; medium and look come from the user (the style gate), never a default'))
        return out
    if '\n' in t:
        out.append(('style', 'CD-STYLE', '%s: the style anchor is one paragraph; join its lines' % where))
    for code, rx, why in (('vague', S['vague_rx'], 'a word that says nothing visible; write the visible result instead '
                           '(锐度、噪点、高光滚降、暗部压到多深)'),
                          ('quality', S['quality_rx'], 'a quality stack; drop it'),
                          ('source', S['source_rx'], 'a specific light source; the light belongs to the location card and the shot, '
                           'the anchor carries shared tone and texture (反差、高光过渡、暗部层次、颗粒)'),
                          ('neg', S['neg_rx'], 'a negative; state the wanted look positively')):
        hits = sorted(set(m.group(0) for m in re.finditer(rx, t)))
        if hits:
            out.append(('style', 'CD-STYLE', '%s: %s (%s)' % (where, why, '、'.join(hits[:6]))))
    labs = [m.group(1).strip() for m in re.finditer(S['label_rx'], t)]
    if labs:
        order = S['labels_ok']
        bad = [x for x in labs if x not in order]
        if bad:
            out.append(('style', 'CD-STYLE', '%s: unknown clause label %s; the labels are %s' % (where, ', '.join(bad), ' / '.join(order))))
        idx = [order.index(x) for x in labs if x in order]
        if idx != sorted(idx) or len(idx) != len(set(idx)):
            out.append(('style', 'CD-STYLE', '%s: clauses out of order or repeated; the order is %s' % (where, ' → '.join(order))))
        if 'Style' not in labs:
            out.append(('style', 'CD-STYLE', '%s: no `Style` clause; it carries the medium' % where))
    return out


# ---------------------------------------------------------------- the reading window

def budget(sc, base):
    """the token window the squeeze ladder works to, or None when no hard cap is enforced.
    Precedence: spec `budget` -> env `SCENE_BUDGET` -> `cd_rules: false` (engine `base`) ->
    `engine_defaults.json` `budget` -> engine `base` + `over`. Default in engine_defaults.json is "none"."""
    sp = _spec(sc)
    off_vals = ('none', 'off', 'unlimited', '0')
    if 'budget' in sp:
        v = sp['budget']
        if v is None or v is False or v == 0:
            return None
        if isinstance(v, str) and v.strip().lower() in off_vals:
            return None
        try:
            n = int(v)
            return n if n > 0 else None
        except (TypeError, ValueError):
            return None
    env = (os.environ.get('SCENE_BUDGET') or '').strip().lower()
    if env:
        if env in off_vals:
            return None
        if env in ('on', 'default'):
            return int(base) if not on(sc) else int(base) + int(lib().get('budget', {}).get('over', 0))
        try:
            n = int(env)
            return n if n > 0 else None
        except ValueError:
            pass
    if not on(sc):
        return int(base)
    try:
        with open(os.path.join(HERE, 'engine_defaults.json'), encoding='utf-8') as f:
            dv = json.load(f).get('budget')
        if dv is False or dv == 0 or (isinstance(dv, str) and dv.strip().lower() in off_vals):
            return None
        if dv is not None and dv != '':
            n = int(dv)
            return n if n > 0 else None
    except (OSError, ValueError, TypeError):
        pass
    return int(base) + int(lib().get('budget', {}).get('over', 0))


# ---------------------------------------------------------------- lens

def lens_reset(sc):
    sc._cd_last_view = None


def lens_sentence(sc, b):
    """the shot's field-of-view block, on a view change only ('' otherwise); never squeezed."""
    if not on(sc, 'lens'):
        return ''
    Lz = lib()['lens']
    v = str(getattr(b, 'view', None) or (b.get('view') if hasattr(b, 'get') else '') or '')
    prev = getattr(sc, '_cd_last_view', None)
    sc._cd_last_view = v
    if not v or v in Lz['skip'] or v not in Lz['blocks'] or v == prev:
        return ''
    lang = getattr(sc, 'lang', 'zh')
    blk = Lz['blocks'][v]
    return blk[lang]


# ---------------------------------------------------------------- weak position words

def _walk(node, path, out, skip):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in skip:
                continue
            _walk(v, path + ('.' if path else '') + str(k), out, skip)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, '%s[%d]' % (path, i), out, skip)
    elif isinstance(node, str) and node.strip():
        out.append((path, node))
    return out


def weak_findings(sc):
    if not on(sc, 'weak'):
        return []
    Wk = lib()['weak']
    skip = set(Wk['skip_keys'])
    leaves = _walk(_spec(sc), '', [], skip)
    out = []
    seen = set()
    for path, s in leaves:
        is_zh = bool(re.search(r'[一-鿿]', s))
        if is_zh != (getattr(sc, 'lang', 'zh') == 'zh'):
            continue        # only the words of the build's language print
        for r in Wk['zh' if is_zh else 'en']:
            m = re.search(r['rx'], s)
            if not m:
                continue
            key = (path, m.group(0))
            if key in seen:
                continue
            seen.add(key)
            a = max(0, m.start() - 14)
            out.append(('spec', 'CD-WEAK', '%s: weak position word "%s" in "…%s…"; write %s' % (
                path, m.group(0), s[a:m.end() + 10], r['instead'])))
    return out[:12]


# ---------------------------------------------------------------- lines

def _say_secs(line, lang_hint=''):
    R = lib()['lines']['rate']
    s = re.sub(r'[{}「」"“”]', '', line or '')
    han = len(re.findall(r'[一-鿿]', s))
    kana = len(re.findall(r'[぀-ヿ]', s))
    hangul = len(re.findall(r'[가-힯]', s))
    words = len(re.findall(r"[A-Za-zÀ-ɏ']+", s))
    ja = kana > 0 or (lang_hint or '').lower().startswith(('ja', '日'))
    t = 0.0
    if ja:
        t += (kana + han * R['kanji_ja_morae']) / R['kana_per_s']
    else:
        t += han / R['han_per_s']
    t += hangul / R['hangul_per_s'] + words / R['words_per_s']
    t += len(re.findall(r'[。！？!?…]|\.(?:\s|$)', s)) * R['pause_long']
    t += len(re.findall(r'[，、,；;：:]', s)) * R['pause_short']
    return round(t, 1)


def _lines(sc):
    rows = []
    for b in getattr(sc, 'beats', None) or []:
        w = b.get('_w') or {}
        for ln in w.get('lines') or []:
            try:
                a = float(ln['a'])
            except (KeyError, TypeError, ValueError):
                continue
            rows.append({'a': a, 'line': ln.get('line') or '', 'sp': ln.get('sp'), 'lang': ln.get('lang') or '',
                         'te': float(getattr(b, 'te', 0) or 0), 'shot': getattr(b, 'i', 0) + 1})
    rows.sort(key=lambda r: r['a'])
    return rows


def lines_extra(sc):
    """the sentences LINES gets: the clean voice with any line, the one-second quiet with two or more."""
    if not on(sc, 'lines'):
        return ''
    rows = _lines(sc)
    if not rows:
        return ''
    lang = getattr(sc, 'lang', 'zh')
    Lx = lib()['lines']
    out = [Lx['clean'][lang]]
    if _spec(sc).get('quick') is True:
        out.append('每段连续对白前后留出人声空隙，段内按表演节奏自然接话。')
    elif len(rows) > 1:
        out.append(Lx['gap'][lang])
    return ('' if lang == 'zh' else ' ').join(out)


def line_findings(sc):
    if not on(sc, 'lines'):
        return []
    rows = _lines(sc)
    gap = lib()['lines']['gap_s']
    dur = float(getattr(sc, 'dur', 0) or 0)
    out = []
    if _spec(sc).get('quick') is True:
        previous, end = None, 0
        for b in sc.beats:
            for ln in b.get('say') or []:
                g = ln.get('group', 1)
                if g != previous and ln['t'] - end < gap - 1e-6:
                    out.append(('lines', 'CD-GROUP-GAP', 'check %.2fs before dialogue group %s' % (ln['t'] - end, g)))
                previous, end = g, ln['until']
                need = _say_secs(ln['line'], ln.get('lang', ''))
                if need > end - ln['t'] + 0.3:
                    out.append(('lines', 'CD-LINE-FIT', 'shot %d at %gs: %.2fs for about %.1fs of speech' %
                                (b.i + 1, ln['t'], end - ln['t'], need)))
        if previous and dur - end < gap - 1e-6:
            out.append(('lines', 'CD-GROUP-GAP', 'check %.2fs after dialogue group %s' % (dur - end, previous)))
        return out
    for i, r in enumerate(rows):
        need = _say_secs(r['line'], r['lang'])
        end = r['a'] + need
        tag = 'line %d at %gs (shot %d) takes ~%gs to say' % (i + 1, r['a'], r['shot'], need)
        nxt = rows[i + 1]['a'] if i + 1 < len(rows) else None
        # one CHECK per line, the worst first: past the clip, then into the next line, then over its shot's cut
        if dur and end > dur - 0.3:
            out.append(('lines', 'CD-LINE-FIT', '%s and runs to ~%.1fs, past the clip\'s %gs: start it earlier, give the clip '
                        'more seconds or split it, or ask the user about shortening it (never cut words silently)' % (tag, end, dur)))
        elif nxt is not None and nxt - end < gap:
            room = nxt - end
            how = ('it overlaps the next line by ~%.1fs' % -room) if room < 0 else ('only ~%.1fs of quiet before the next line' % room)
            out.append(('lines', 'CD-LINE-GAP', '%s; %s at %gs: keep %gs of quiet between lines (move the next line later, or '
                        'ask the user about shortening)' % (tag, how, nxt, gap)))
        elif r['te'] and end > r['te'] + 0.5:
            out.append(('lines', 'CD-LINE-CUT', '%s and runs to ~%.1fs, past its shot\'s cut at %gs: start it earlier or give '
                        'its beat more seconds' % (tag, end, r['te'])))
    return out


# ---------------------------------------------------------------- one name per person

def tag_findings(sc):
    """CHECK CD-TAG: a person whose @tag is not the name of their own picture (`sheet`). The original design is one
    name: the tag the prompt writes is the picture's name, so the pictures row and every shot say the same thing; a
    second picture name belongs only to a costume or state (`costumes`/`states` with their own `sheet`)."""
    if not on(sc):
        return []
    out = []
    cast = set(getattr(sc, 'cast', None) or [])
    for tag, P in (getattr(sc, 'people', None) or {}).items():
        if cast and tag not in cast:
            continue        # the people of this part only
        sh = P.get('sheet') if isinstance(P, dict) else None
        if isinstance(sh, str) and sh.startswith('@') and sh != tag:
            if _spec(sc).get('quick') is True and sc.label(tag) == sh:
                continue
            out.append(('people', 'CD-TAG', '%s draws its picture %s: the prompt names one person two ways; rename the person '
                        'to %s in the bible and the specs (a costume or state keeps its own `sheet`)' % (tag, sh, sh)))
    return out


def findings(sc):
    return style_findings(sc) + weak_findings(sc) + line_findings(sc) + tag_findings(sc)
