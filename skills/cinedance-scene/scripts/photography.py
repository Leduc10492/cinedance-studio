"""Shared Seedance checks. Diagnose field ownership without rewriting creative text."""
from pathlib import Path
import re


def style_mode(opts):
    if not isinstance(opts, dict):
        raise ValueError('delivery must be an object')
    source = opts.get('style_source')
    locked = opts.get('style_verbatim', False)
    if not isinstance(locked, bool):
        raise ValueError('delivery.style_verbatim must be boolean')
    if (locked or source is not None) and not (isinstance(source, str) and source.strip()):
        raise ValueError('a verbatim style needs delivery.style_source')
    return 'verbatim' if locked else 'inherited' if source else 'authored'


# Technical literals are scoped to declared controls. Do not let an entire
# paragraph in keep mask the prefix, or swallow the next sentence.
_LABEL = re.compile(r'(?i)(?<![a-z])(?:lighting|colou?r|surface\s*realism|camera|lens|exposure|materials?|光线|灯光|用光|光色|色彩|材质|表面质感|曝光|机位)\s*[：:]')
_CONTROL = re.compile(r'(?i)(?:LUT[-_]\w+|(?:LUT|Audio|LogC\d*|Colou?r|色彩空间|色彩管理|音频)\s*[:：=][^。；;\n]+)')
# Strong temporal or state-change evidence, not the presence of a light source.
_CHANGE = re.compile(
    r'开合(?:一次|两次|几次|时|后)|(?<!没有)(?<!尚未)(?<!未)(?<!没)(?:打开|拉开|推开|关上|合上|开启|关闭)(?:冰箱|门|窗|灯|电源|开关)'
    r'|(?:开灯|关灯|熄灯|开门|关门)(?:时|后|前|一瞬)|(?:忽然|突然|逐渐|渐渐|随即|随后|接着|瞬间|慢慢|猛地)(?:变[暗亮]|亮|暗|熄|闪|照|扫)'
    r'|(?<!不)随着?[^，。；\n]{1,12}(?:移动|掠过|变化|改变|变亮|变暗)|(?:第?\d+(?:\.\d+)?秒)(?:时|后|起|，)'
    r'|(?:亮起|熄灭|暗下去|亮起来)(?:又|再|一次)|先[^。；\n]{1,12}再(?:亮|暗|熄|开|关)'
    r'|(?i:\b(?:switches?|turns?) (?:on|off)\b|\b(?:brightens|dims|flickers) (?:as|when)\b)')
_LOCAL = re.compile(
    r'(?:本镜头|当前机位|镜头\d+|切到|特写|近景|俯拍|仰拍|逆光下|焦内|前景|后景)[^，。；\n]{0,16}(?:焦点|轮廓|清晰|清楚|亮|暗|光|纹理|细节|分得开)'
    r'|(?:光|影|反射|倒影)[^，。；\n]{0,8}(?:落在|投在|照在|扫过|掠过|穿过|照亮|打在)'
    r'|(?<!不)(?:随着?|受)[^，。；\n]{0,8}(?:受力|转身|移动|动作|视角|拉伸|推开|开合)[^，。；\n]{0,7}(?:改变|变化|移动|变形|收紧|松开)'
    r'|(?:镜头|摄影机)(?:缓缓|慢慢)?(?:推进|横移|后退|跟随|摇向)|\b\d+\s*mm\b.{0,6}(?:跟拍|推近|侧拍)')


def compact(value):
    return re.sub(r'[\s，,。.!！?？；;]', '', value) if isinstance(value, str) else ''


def style_line(source):
    if not source:
        return ''
    return next((line for line in source.splitlines() if re.match(r'(?i)^\s*(?:Style|风格)\s*[:：]', line)), '')


def controls(style):
    """Technical clauses that must survive a rewrite of inherited project style."""
    return [m[0].strip() for m in _CONTROL.finditer(style) if not m[0].lower().startswith(('color', 'colour'))]


def source_details(value):
    """Inspect authored source descriptions only, including bilingual card fields."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key in ('zh', 'en', 'key', 'what', 'lands', 'place', 'dark'):
            if key in value:
                yield from source_details(value[key])


def check(spec, style, place, *, inherited='', quick=False):
    opts = spec.get('delivery') or {}
    mode = style_mode(opts)
    keep = opts.get('keep', [])
    if not isinstance(keep, list) or any(not isinstance(k, str) or not k.strip() for k in keep):
        raise ValueError('delivery.keep must be a list of literal strings')
    problems = []
    if mode == 'verbatim' and not style:
        problems.append('delivery.style_verbatim requires an actual style_prefix')
    if style and mode != 'verbatim':
        body = style
        for literal in keep:
            # A protected colour-management setting can share a label with
            # a legacy column. It cannot exempt other labels or shot actions.
            payload = re.split(r'[:：=]', literal, maxsplit=1)[-1]
            if (_CONTROL.fullmatch(literal.rstrip('。')) and not _LABEL.search(payload)
                    and not _LOCAL.search(payload) and not _CHANGE.search(payload)):
                body = body.replace(literal, ' ')
        if _LABEL.search(body) or len(re.findall(r'(?i)\bstyle\s*[：:]', body)) > 1:
            problems.append('style_prefix 只写一段共同影调与质感。拆出 Lighting / Color / Surface realism 等栏目，固定光源放 place.light，逐镜光色材质放 beats[i].light')
        if _LOCAL.search(body) or _CHANGE.search(body):
            problems.append('style_prefix 有局部机位、受光或动作。将视角下的曝光、材质移入 beats[i].light，时变效果写在 do')
        if quick and not (style.startswith('Style：') and style.endswith('。') and
                          len([x for x in re.split(r'[。；，、,;]', style[6:]) if x.strip()]) > 1):
            problems.append('style_prefix needs one Style： paragraph with shared tone and texture, ending in 。')
        for phrase in controls(inherited):
            if phrase not in style and phrase not in keep:
                problems.append('style_prefix must preserve inherited control: ' + phrase)
    common = place.get('light') if isinstance(place, dict) else None
    prose = common
    if isinstance(common, dict) and not common.get('key'):
        prose = common.get(spec.get('lang') or 'zh') or common.get('zh') or common.get('en')
    if any(_CHANGE.search(line) for line in source_details(common)):
        problems.append('place.light 只写固定光源、位置和初态。把开关、遮挡等光变移入对应 beats[i].do')
    beats = spec.get('beats') or []
    per_shot = quick or isinstance(prose, str) or any('light' in b or 'light_hold' in b for b in beats)
    if per_shot and not (compact(prose) or isinstance(common, dict) and common.get('key')):
        problems.append('place.light needs the initial source and position')
    local = [('place.light', prose)]
    for i, b in enumerate(beats):
        key = 'beats[%d].light' % i
        if 'light_hold' in b:
            if not i or 'light' in b or not compact(b['light_hold']):
                problems.append(key + '_hold must explain continued light after a previous shot, instead of light')
            continue
        light = compact(b.get('light')).lower()
        if per_shot and (light in {'', '同上', '同前', '无', 'n/a', 'tbd', '待定', '待补'} or '\n' in b['light']):
            problems.append(key + ' 缺少可见的光色、曝光或表面反应。光线无变化且无新信息时说明 light_hold')
        elif b.get('light'):
            local.append((key, b['light']))
    if style and mode != 'verbatim':
        for name, value in local:
            if compact(value) and compact(value) in compact(style):
                problems.append('remove ' + name + ' from style_prefix')
    if problems:
        raise ValueError('CD-PHOTOGRAPHY ' + ' | '.join(problems))
    return mode


def validate_scene(sc, base, originals, project):
    """Check resolved Bible values even for direct g40 builds and Quick replays."""
    doc = sc.spec
    opts = doc.get('delivery') or {}
    bible = project.bible if project else sc.bible or {}
    inherited = sc.T(bible.get('style_prefix') or bible.get('style')) or ''
    style = sc.T(doc.get('style_prefix')) or inherited
    # Full legacy scenes may turn off the style block altogether. A disabled
    # block cannot satisfy a lock. Structured light.key rigs keep the solver.
    if doc.get('cd_rules') is False or doc.get('cd_style') is False:
        style = ''
    mode = check(doc, style, sc.place, inherited=inherited, quick=doc.get('quick') is True)
    if opts.get('style_source'):
        via = opts['style_source']
        source = (originals or {}).get(via)
        if via == 'request.txt':
            path = Path(base) / 'request.txt'
            source = path.read_text(encoding='utf-8-sig') if path.is_file() else ''
        elif via in ('bible.json#style', 'bible.json#style_prefix') and bible.get(via.split('#')[1]):
            source = sc.T(bible[via.split('#')[1]])
        if not source:
            raise ValueError('unverified delivery.style_source, supply request.txt or an original project source')
        if mode == 'verbatim':
            if style not in source or (via.startswith('bible.json#') and style != source):
                raise ValueError('delivery.style_verbatim requires the exact text in style_source')
        else:
            for literal in controls(style_line(source)):
                if literal not in style and literal not in opts.get('keep', []):
                    raise ValueError('style_prefix must preserve inherited control: ' + literal)
    if not style:
        return 'omitted'
    return 'inherited' if mode == 'authored' and inherited and not doc.get('style_prefix') else mode


def verify_output(sc, text, blocks, require):
    """A later writer fallback or budget pass must not discard locked controls or authored light."""
    opts = sc.spec.get('delivery') or {}
    if opts.get('style_verbatim'):
        bible = sc.bible or {}
        value = sc.T(sc.spec.get('style_prefix') or bible.get('style_prefix') or bible.get('style'))
        require(blocks.get('STYLE') == value, 'locked style changed or absent from STYLE')
    for phrase in opts.get('keep', []):
        require(phrase in text, 'missing protected delivery.keep control: ' + phrase)
    lines = blocks.get('SHOTS', '').splitlines()[1:]
    for i, beat in enumerate(sc.spec.get('beats') or []):
        if beat.get('light'):
            rows = [j for j, shot in enumerate(sc.beats) if shot.src == i]
            value = beat['light']
            for tag in sorted(sc.spec.get('people', {}), key=len, reverse=True):
                if tag in value:
                    value = re.sub(re.escape(tag) + r'(?![A-Za-z0-9_-])', lambda _: sc.label(tag), value)
            require(rows and all(j < len(lines) and compact(value) in compact(lines[j]) for j in rows),
                    'beats[%d].light missing from its final shot' % i)
