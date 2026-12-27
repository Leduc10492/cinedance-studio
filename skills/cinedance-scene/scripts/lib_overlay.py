"""The words overlay.

`lib_w402.json` holds the rewrites of strings that live in lib40.json, lib_blocking.json, lib_acting.json and
lib_lint.json: positive wording (what is there, never what is not), no device, crew or production nouns, the
over-the-shoulder and eye wordings, the sound bed. Each entry is keyed by the dotted path of the node it replaces
("fixes.F-NEG", "words.start_off"; "/replace/L26d.scar" when a key itself holds a dot); a path that does not exist
yet is created. Each library loader applies its section once, right after reading its own file, so the original
files stay byte-identical and the overlay wording wins at run time. Standard
library only.
"""
import copy
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, 'lib_w402.json')
_OV = None


def overlay():
    global _OV
    if _OV is None:
        if os.path.exists(PATH):
            with open(PATH, encoding='utf-8') as f:
                _OV = json.load(f)
        else:
            _OV = {}
        cd = os.path.join(HERE, 'lib_cd.json')      # CineDance 1.2.0: its position-word rewrites win over lib_w402
        if os.path.exists(cd):
            with open(cd, encoding='utf-8') as f:
                for name, sec in (json.load(f).get('overlay') or {}).items():
                    if isinstance(sec, dict):
                        cur = _OV.get(name) if isinstance(_OV.get(name), dict) else {}
                        cur.update(sec)
                        _OV[name] = cur
    return _OV


def entries(name):
    """The {dotted path: node} entries of one library ('lib40', 'lib_blocking', 'lib_acting', 'lib_lint')."""
    sec = overlay().get(name)
    return sec if isinstance(sec, dict) else {}


def apply(L, name):
    """Replace every node of library `name` that the overlay names (in place); returns L."""
    for path, node in entries(name).items():
        # "a.b.c", or "/a/b.c/d" when a key itself holds a dot (lib_lint replace "L26d.scar")
        parts = path[1:].split('/') if path.startswith('/') else path.split('.')
        cur = L
        ok = True
        for k in parts[:-1]:
            if isinstance(cur, list):
                try:
                    cur = cur[int(k)]
                except (ValueError, IndexError):
                    ok = False
                    break
            elif isinstance(cur, dict):
                if not isinstance(cur.get(k), (dict, list)):
                    cur[k] = {}
                cur = cur[k]
            else:
                ok = False
                break
        if not ok:
            continue
        last = parts[-1]
        if isinstance(cur, list):
            try:
                cur[int(last)] = copy.deepcopy(node)
            except (ValueError, IndexError):
                pass
        else:
            cur[last] = copy.deepcopy(node)
    return L
