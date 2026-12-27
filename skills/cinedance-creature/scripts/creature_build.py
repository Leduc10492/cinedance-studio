#!/usr/bin/env python3
"""Build and check the step prompts of the photographed-creature recipe from one card.

usage:
  python3 creature_build.py CARD.json                 # print every prompt, the reference order, then the check
  python3 creature_build.py CARD.json --out DIR       # also write DIR/<id>_<step>.txt and DIR/<id>_refs.txt
  python3 creature_build.py CARD.json --requests      # print the generation requests as JSON (nothing is sent)
  python3 creature_build.py CARD.json --check-only    # only the check; exit 1 on errors
  python3 creature_build.py --self-test               # rebuild examples/cards and compare with examples/prompts

The card is one JSON object; every field is described in references/card.md. Steps:
  1 sculpt  - grey clay sculpt (Seedream 5.5, Recraft 4.1 or Soul 2.0), black background, no colour
  2 face    - face donor portrait, only when "human_face" is true (Soul 2.0)
  3 swatch  - one macro swatch per material, 1 to 4 materials (Soul 2.0, 1:1)
  4 final   - the photo (Seedream 5.5) with the sculpt, the face and the swatches as image references
              (Image 1 sculpt, Image 2 face if any, then the swatches), ending in one photo block:
              "iphone" (default), "screen_test" (dark room) or "screen_test_light" (light grey studio).
              Giants ("giant": true) get the white plastic chair line before the photo block.

Prompt text is written word for word from the templates below; edit the card, not the prompt.
The check prints ERRORS (the prompt must not be used) and WARNINGS (read and decide).
Exit codes: 0 = OK, 1 = errors, 2 = usage.
The script writes text only. It sends nothing and spends nothing. Python 3.9+, standard library only.
"""
import copy
import glob
import json
import os
import re
import sys

PHOTO_BLOCKS = {
    "iphone": (
        "A casual phone snapshot taken with the built-in flash: one hard light straight from the camera, "
        "a plain dark grey wall close behind with a sharp shadow of the character on it, a stained concrete "
        "floor where the floor is in frame, slight noise and muted colour, dirt and wear left as they are. "
        "An ordinary, unstaged photo."
    ),
    "screen_test": (
        "A staged screen-test photo in a plain dark room: one shaped key light from high on one side, "
        "a clean frame, the character posing for the camera, a sharp shadow falling across the dark grey wall, "
        "the corners of the frame falling into darkness."
    ),
    "screen_test_light": (
        "A staged screen-test photo on a light grey seamless studio backdrop: one soft key light from the side, "
        "a soft shadow on the backdrop and the floor, a clean frame, the character posing for the camera."
    ),
}

CHAIR_LINE = "An ordinary white plastic chair stands beside the character for scale"

FRAMING = {
    "chest-up": "Chest-up bust, cut just below the chest",
    "waist-up": "Waist-up, cut at the hips",
    "full-length": "Full-length, the whole body from the top of the head to the feet, with a little space above and below",
}

SCULPT_MODELS = {"seedream_5_5": "Seedream 5.5", "recraft_v4_1": "Recraft 4.1", "soul_2": "Soul 2"}
ASPECTS = {
    "seedream_5_5": {"1:1", "4:3", "3:4", "16:9", "9:16", "3:2", "2:3", "21:9"},
    "recraft_v4_1": {"1:1", "3:4", "4:3", "4:5", "5:4", "3:2", "2:3", "16:9", "9:16"},
    "soul_2": {"1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3"},
}
FINAL_MODEL = "seedream_5_5"
MAX_REFS = 10  # Seedream 5.5 image_references

# Words that pull the image toward a glossy render or a stock look (all prompts).
BANNED = [
    "cinematic", "photorealistic", "photo-realistic", "hyperrealistic", "hyper-realistic", "realistic",
    "masterpiece", "award-winning", "award winning", "8k", "4k", "ultra detailed", "ultra-detailed",
    "highly detailed", "hyper detailed", "octane", "unreal engine", "trending", "epic", "premium",
    "stunning", "beautiful", "dramatic lighting", "volumetric", "bokeh", "iphone", "canon", "nikon",
    "sony", "leica", "arri", "mm lens",
]
COLOUR_WORDS = ["red", "blue", "green", "yellow", "orange", "purple", "pink", "brown", "black-and-white",
                "gold", "golden", "silver", "amber", "ivory", "cream", "tan", "rust", "rusted", "rusty",
                "dark", "pale", "white"]
BIRTH = re.compile(r"\b(emerge|emerges|grow|grows|rise|rises|sprout|sprouts|run|runs)\s+from\b", re.I)
END = re.compile(r"\b(end|ends)\s+(in|at|on|above|below|behind|over|under|just|as)\b", re.I)
SINGULAR = re.compile(r"^(one|a single|single|1)$", re.I)
# A face donor is a synthetic face: describe age, skin, hair and eyes, never a real or famous person.
REAL_PERSON = re.compile(r"\b(look(s|ing)? like|lookalike|look-alike|resembl\w*|celebrit\w*|famous|actor|actress|"
                         r"singer|politician|model named|the face of)\b", re.I)
NEGATION = re.compile(r"\b(no|not|never|without|nothing|none)\b", re.I)

KNOWN_KEYS = {"id", "world", "concept", "framing", "angle", "aspect", "body", "head", "appendages", "hands",
              "feet", "forms", "costume", "prop", "pose", "expression", "human_face", "face", "materials",
              "finish", "counts", "wear", "giant", "scale_note", "mode", "sculpt_models", "sculpt_takes", "notes", "rewrite"}
APPENDAGE_KEYS = {"count", "name", "root", "joint", "end"}
# 1.2.5: the rules of taste. Under `rewrite: "advise"` each prints as ADVICE and the prompts are built as the card says.
TASTE = re.compile(r"^(FEET_MISSING|MATERIALS:|WEAR:|COSTUME:|APPENDAGE_\d+_COUNT|HANDS_COUNT|COUNTS\b|BANNED:|"
                   r"CAMERA_NUMBERS|APPENDAGE_ROOT_END)")

# 1.2.5 (intent first): `rewrite` "advise" keeps the design as it stands: a rule of taste prints as advice and the
# output is written; "fix" is this script as shipped. The card's field wins, then env SCENE_REWRITE, then `rewrite` in the scene
# engine's engine_defaults.json, else "fix".
def rewrite_mode(spec=None):
    v = spec.get("rewrite") if isinstance(spec, dict) else None
    if isinstance(v, str) and v.strip().lower() in ("advise", "fix"):
        return v.strip().lower()
    env = (os.environ.get("SCENE_REWRITE") or "").strip().lower()
    if env in ("advise", "fix"):
        return env
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        with open(os.path.join(here, "..", "..", "cinedance-scene", "scripts", "engine_defaults.json"), encoding="utf-8") as fh:
            d = str(json.load(fh).get("rewrite") or "").strip().lower()
    except (OSError, ValueError):
        d = ""
    return d if d in ("advise", "fix") else "fix"

MATERIAL_KEYS = {"name", "swatch", "colour", "where", "ref"}
FACE_KEYS = {"who", "skin", "hair", "eyes", "shirt"}


def words(s):
    return len(re.findall(r"[A-Za-z0-9'’-]+", s))


def sentence(s):
    s = s.strip()
    if not s:
        return s
    s = s[0].upper() + s[1:]
    return s if s[-1] in ".!?" else s + "."


def appendage(a):
    # "One horn emerges ..." / "Two horns emerge ..."
    if SINGULAR.match(a["count"].strip()):
        verbs = ("emerges", "connects", "ends")
    else:
        verbs = ("emerge", "connect", "end")
    return sentence("%s %s %s from %s, %s through %s, and %s %s" % (
        a["count"], a["name"], verbs[0], a["root"], verbs[1], a["joint"], verbs[2], a["end"]))


def join(items, sep="; "):
    return sep.join(i.strip().rstrip(".") for i in items if i and i.strip())


# ------------------------------------------------------------------ prompts

def sculpt_prompt(c):
    f = FRAMING[c["framing"]]
    parts = [
        "A grey clay sculpt of %s, made like a ZBrush digital sculpt: one uniform matte grey clay over the whole "
        "figure, costume and props, with no colour and no paint." % c["concept"].strip().rstrip("."),
        "%s, %s, in a %s frame, the figure centred." % (f, c["angle"], c["aspect"]),
    ]
    body = ["Body: " + sentence(c["body"]), "Head: " + sentence(c["head"])]
    body += [appendage(a) for a in c.get("appendages", [])]
    body.append("Hands: " + sentence(c["hands"]))
    if c.get("feet"):
        body.append("Feet: " + sentence(c["feet"]))
    parts.append(" ".join(body))
    parts.append("Sculpted surface forms: " + sentence(join(c["forms"])))
    cos = list(c.get("costume", []))
    if c.get("prop"):
        cos.append(c["prop"])
    if join(cos):  # an unclothed character without a prop gets no costume line
        parts.append("Costume and props: " + sentence(join(cos)))
    parts.append("Pose: %s; %s. Plain black background, soft studio light from above and one side, "
                 "the whole silhouette readable." % (c["pose"].strip().rstrip("."), c["expression"].strip().rstrip(".")))
    return "\n".join(parts)


def face_prompt(c):
    f = c["face"]
    return (
        "An ordinary %s, %s, %s, %s, a calm neutral expression, looking straight into the lens. "
        "Chest-up, front view, a plain %s. One direct flash from the camera, a plain dark wall close behind, "
        "a sharp shadow on the wall beside the head. No makeup and no retouching: every pore, line and stray hair "
        "stays visible." % (f["who"], f["skin"], f["hair"], f["eyes"], f.get("shirt", "dark grey t-shirt"))
    )


def swatch_prompt(m):
    return (
        "Macro photograph of %s, the material filling the whole square frame edge to edge, seen straight on. "
        "%s %s Direct flash from the camera, sharp across the whole frame, natural colour. Only the material, "
        "with no animal, no object outline, no background and no text."
        % (m["name"], sentence(m["swatch"]), sentence(m["colour"]))
    )


def ref_order(c):
    refs = [("sculpt", "the grey clay sculpt")]
    if c.get("human_face"):
        refs.append(("face", "the face"))
    for i, m in enumerate(c["materials"], 1):
        refs.append(("swatch_%d" % i, m["name"]))
    return refs


def final_prompt(c, mode="iphone"):
    lines = ["Image 1 is the grey clay sculpt: keep its silhouette, pose, proportions, costume, props and framing exactly."]
    n = 2
    if c.get("human_face"):
        lines.append("Image %d is the face: use its skin, eyes, brows and age for the human face only, "
                     "with the expression of the sculpt." % n)
        n += 1
    for m in c["materials"]:
        lines.append("Image %d is %s: copy this material onto %s." % (n, m["name"], m["where"].strip().rstrip(".")))
        n += 1
    head = " ".join(lines)
    desc = ["The character is %s." % c["concept"].strip().rstrip(".")]
    desc += [sentence(x) for x in c.get("finish", [])]
    desc.append(sentence(c["counts"]))
    desc.append("Wear: " + sentence(join(c["wear"])))
    out = [head, " ".join(desc)]
    if c.get("giant"):
        line = CHAIR_LINE
        if c.get("scale_note"):
            line += ", " + c["scale_note"].strip().rstrip(".")
        out.append(line + ".")
    out.append(PHOTO_BLOCKS[mode])
    return "\n".join(out)


def build(c):
    p = {"sculpt": sculpt_prompt(c)}
    if c.get("human_face"):
        p["face"] = face_prompt(c)
    for i, m in enumerate(c["materials"], 1):
        p["swatch_%d" % i] = swatch_prompt(m)
    p["final_iphone"] = final_prompt(c, "iphone")
    p["final_screen_test"] = final_prompt(c, "screen_test")
    p["final_screen_test_light"] = final_prompt(c, "screen_test_light")
    return p


def refs_text(c):
    return "".join("Image %d\t%s\t%s\n" % (i, r, name) for i, (r, name) in enumerate(ref_order(c), 1))


def files_for(c, p):
    """The files --out writes: {file name: text}."""
    out = {"%s_%s.txt" % (c["id"], k): t + "\n" for k, t in p.items()}
    out["%s_refs.txt" % c["id"]] = refs_text(c)
    return out


# ------------------------------------------------------------------ checks

REQUIRED = ["id", "concept", "framing", "angle", "aspect", "body", "head", "hands", "forms", "costume",
            "pose", "expression", "materials", "counts", "wear"]
LISTS = ["appendages", "forms", "costume", "materials", "finish", "wear"]
TEXTS = ["id", "concept", "framing", "angle", "aspect", "body", "head", "hands", "pose", "expression", "counts"]


def _head_noun(name):
    w = re.findall(r"[a-z]+", name.lower())
    if not w:
        return ""
    n = w[-1]
    return n[:-1] if n.endswith("s") and len(n) > 3 else n


def check_card(c):
    err, warn = [], []
    if not isinstance(c, dict):
        return ["CARD: the card must be one JSON object"], warn
    for k in REQUIRED:
        if k not in c or c[k] in (None, "", []):
            if not (k == "costume" and c.get("costume") == []):
                err.append("CARD_MISSING:%s" % k)
    for k in LISTS:
        if k in c and c[k] is not None and not isinstance(c[k], list):
            err.append("TYPE:%s must be a list" % k)
    for k in TEXTS + ["feet", "prop", "scale_note", "mode"]:
        if k in c and c[k] is not None and not isinstance(c[k], str):
            err.append("TYPE:%s must be a string" % k)
    for k in ["forms", "costume", "finish", "wear"]:
        if isinstance(c.get(k), list) and not all(isinstance(x, str) for x in c[k]):
            err.append("TYPE:%s must be a list of strings" % k)
    for k, keys in (("appendages", APPENDAGE_KEYS), ("materials", MATERIAL_KEYS)):
        for i, x in enumerate(c[k] if isinstance(c.get(k), list) else [], 1):
            if not isinstance(x, dict):
                err.append("TYPE:%s[%d] must be an object" % (k, i))
            elif not all(isinstance(x.get(f), str) for f in keys if x.get(f) is not None):
                err.append("TYPE:%s[%d] fields must be strings" % (k, i))
    if isinstance(c.get("face"), dict) and not all(isinstance(v, str) for v in c["face"].values()):
        err.append("TYPE:face fields must be strings")
    for k in ("human_face", "giant"):
        if c.get(k) is not None and not isinstance(c[k], bool):
            err.append("TYPE:%s must be true, false or null" % k)
    if c.get("human_face") and not isinstance(c.get("face"), dict):
        err.append("FACE_MISSING:face (human_face is true; give face.who, skin, hair, eyes)")
    if err:
        return err, warn
    for k in sorted(set(c) - KNOWN_KEYS):
        if not k.startswith("_"):
            warn.append("UNKNOWN_KEY:%s (ignored; typo?)" % k)
    if not re.match(r"^[A-Za-z0-9_-]+$", c["id"]):
        err.append("ID:%r (letters, digits, _ and - only; it becomes a file name)" % c["id"])
    if c["framing"] not in FRAMING:
        err.append("FRAMING:%s (use %s)" % (c["framing"], ", ".join(FRAMING)))
    if c["framing"] == "full-length" and not c.get("feet"):
        err.append("FEET_MISSING: a full-length frame needs the feet or the support named")
    if c["framing"] in ("chest-up", "waist-up") and c.get("feet"):
        warn.append("FEET_OUT_OF_FRAME: a %s frame cuts above the feet; the Feet line may pull them into view"
                    % c["framing"])
    models = c.get("sculpt_models", list(SCULPT_MODELS))
    if not isinstance(models, list) or not models:
        err.append("SCULPT_MODELS: a non-empty list of %s" % ", ".join(SCULPT_MODELS))
        models = []
    for mdl in models:
        if mdl not in SCULPT_MODELS:
            err.append("SCULPT_MODEL:%s" % mdl)
        elif c["aspect"] not in ASPECTS[mdl]:
            err.append("ASPECT:%s not offered by %s" % (c["aspect"], mdl))
    if c["aspect"] not in ASPECTS[FINAL_MODEL]:
        err.append("ASPECT:%s not offered by %s (the final)" % (c["aspect"], FINAL_MODEL))
    takes = c.get("sculpt_takes", 2)
    if not isinstance(takes, int) or isinstance(takes, bool) or not 1 <= takes <= 4:
        err.append("SCULPT_TAKES:%r (1 to 4 per model)" % (takes,))
    mats = c["materials"]
    if not 1 <= len(mats) <= 4:
        err.append("MATERIALS:%d (one to four swatches)" % len(mats))
    for i, m in enumerate(mats, 1):
        for k in ("name", "swatch", "colour", "where"):
            if not m.get(k):
                err.append("MATERIAL_%d_MISSING:%s" % (i, k))
        for k in sorted(set(m) - MATERIAL_KEYS):
            warn.append("UNKNOWN_KEY:materials[%d].%s" % (i, k))
    names = [m.get("name", "").strip().lower() for m in mats]
    if len(set(names)) != len(names):
        err.append("MATERIAL_TWICE: two swatches with the same name")
    if not 2 <= len(c["wear"]) <= 3:
        err.append("WEAR:%d (two or three concrete marks)" % len(c["wear"]))
    if len(c.get("costume", [])) > 4:
        err.append("COSTUME:%d pieces (four at most)" % len(c["costume"]))
    if not c.get("costume") and not c.get("prop"):
        warn.append("COSTUME_EMPTY: no costume and no prop, so the sculpt has no costume line; "
                    "write one entry such as 'the whole body left bare' to say it on purpose")
    if len(c.get("appendages", [])) > 4:
        warn.append("APPENDAGES:%d groups; more than four rarely holds" % len(c["appendages"]))
    for i, a in enumerate(c.get("appendages") or [], 1):
        for k in ("count", "name", "root", "joint", "end"):
            if not a.get(k):
                err.append("APPENDAGE_%d_MISSING:%s" % (i, k))
        for k in sorted(set(a) - APPENDAGE_KEYS):
            warn.append("UNKNOWN_KEY:appendages[%d].%s" % (i, k))
        if a.get("count") and not re.match(r"^(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
                                            r"a pair of|a single|\d+)\b", a["count"].strip(), re.I):
            err.append("APPENDAGE_%d_COUNT:%r is not a number" % (i, a["count"]))
        noun = _head_noun(a.get("name", ""))
        if noun and noun not in c["counts"].lower():
            warn.append("COUNTS_MISSING:%s (appendage %d is not repeated in the counts line)" % (a.get("name"), i))
    if any(not all(a.get(k) for k in APPENDAGE_KEYS) for a in c.get("appendages") or []):
        return err, warn  # the prompts cannot be built from a broken appendage
    if not re.search(r"\b(no|none|zero|one|two|three|four|five|six|seven|eight|\d+)\b", c["hands"], re.I):
        err.append("HANDS_COUNT: say how many hands and digits, or 'none'")
    if not re.search(r"\b(one|two|three|four|five|six|seven|eight|nine|ten|\d+)\b", c["counts"], re.I):
        err.append("COUNTS: the counts line has no numbers")
    if c.get("human_face"):
        f = c["face"]
        for k in ("who", "skin", "hair", "eyes"):
            if not f.get(k):
                err.append("FACE_MISSING:%s" % k)
        for k in sorted(set(f) - FACE_KEYS):
            warn.append("UNKNOWN_KEY:face.%s" % k)
        for k, v in f.items():
            if isinstance(v, str) and REAL_PERSON.search(v):
                err.append("FACE_REAL_PERSON:face.%s (faces are synthetic: describe age, skin, hair, eyes, "
                           "never a real or famous person)" % k)
    elif c.get("face"):
        warn.append("FACE_IGNORED: human_face is not true, so the face is not used")
    if c.get("giant") is None:
        warn.append("GIANT not set: is the character big enough to need the chair?")
    if c.get("scale_note") and not c.get("giant"):
        warn.append("SCALE_NOTE_IGNORED: scale_note is used only when giant is true")
    if c.get("mode", "iphone") not in PHOTO_BLOCKS:
        err.append("MODE:%s (iphone, screen_test, screen_test_light)" % c.get("mode"))
    for k in ["body", "head", "hands", "feet", "pose", "expression", "counts", "prop"]:
        v = c.get(k)
        if isinstance(v, str) and len(NEGATION.findall(v)) >= 3:
            warn.append("NEGATIVE_LIST:%s (three or more 'no/without'; say what is there instead)" % k)
    nref = len(ref_order(c))
    if nref > MAX_REFS:
        err.append("REFS:%d (Seedream 5.5 takes ten at most)" % nref)
    return err, warn


def check_prompts(c, p):
    err, warn = [], []
    for k, t in p.items():
        low = t.lower()
        for b in BANNED:
            if re.search(r"(?<![a-z])" + re.escape(b) + r"(?![a-z])", low):
                err.append("BANNED:%s in %s" % (b, k))
        if re.search(r"\b\d{2,3}\s?mm\b|\bf/\d", low):
            err.append("CAMERA_NUMBERS in %s (no focal lengths or f-numbers)" % k)
        if "<" in t or ">" in t or "[" in t or "]" in t:
            err.append("PLACEHOLDER_LEFT in %s" % k)
    s = p["sculpt"]
    if not s.startswith("A grey clay sculpt of "):
        err.append("SCULPT_START")
    for a in c.get("appendages", []):
        sent = appendage(a)
        if not (BIRTH.search(sent) and END.search(sent)):
            err.append("APPENDAGE_ROOT_END:%s (the end field starts with in/at/on/above/below/just...)" % a.get("name"))
    for col in COLOUR_WORDS:
        if re.search(r"\b%s\b" % col, s, re.I):
            warn.append("SCULPT_COLOUR:%s (the sculpt is grey clay; colours belong to the final)" % col)
    if words(s) > 330:
        warn.append("SCULPT_LONG:%d words (aim for 150-300)" % words(s))
    for k in [x for x in p if x.startswith("final_")]:
        t = p[k]
        mode = k[len("final_"):]
        if not t.startswith("Image 1 is the grey clay sculpt"):
            err.append("FINAL_START in %s" % k)
        if not t.endswith(PHOTO_BLOCKS[mode]):
            err.append("PHOTO_BLOCK in %s" % k)
        if sum(t.count(b) for b in PHOTO_BLOCKS.values()) != 1:
            err.append("PHOTO_BLOCK_TWICE in %s" % k)
        if "copy this material onto" not in t:
            err.append("NO_SWATCH_LINE in %s" % k)
        nums = [int(x) for x in re.findall(r"\bImage (\d+) is\b", t)]
        if nums != list(range(1, len(nums) + 1)):
            err.append("IMAGE_NUMBERS %s in %s" % (nums, k))
        if len(nums) != len(ref_order(c)):
            err.append("IMAGE_COUNT %d != refs %d in %s" % (len(nums), len(ref_order(c)), k))
        if c.get("human_face") and "is the face" not in t:
            err.append("FACE_LINE_MISSING in %s" % k)
        if not c.get("human_face") and "is the face" in t:
            err.append("FACE_LINE_WITHOUT_FACE in %s" % k)
        if bool(c.get("giant")) != (CHAIR_LINE in t):
            err.append("CHAIR in %s" % k)
        if words(t) > 330:
            warn.append("FINAL_LONG:%d words in %s" % (words(t), k))
    return err, warn


def run_checks(c, mode=None):
    """Card check, then (if the card holds) build and prompt check. Returns (prompts or None, errors, warnings).
    1.2.5: under "advise" a rule of taste (TASTE) moves from the errors to the warnings as "ADVICE <code>" and the
    prompts are built; `mode` "fix" is the check as shipped (the self-test)."""
    advise = (mode or rewrite_mode(c)) == "advise"

    def split(errs):
        soft = [e for e in errs if advise and TASTE.match(e)]
        return [e for e in errs if e not in soft], ["ADVICE " + e for e in soft]

    e1, w1 = check_card(c)
    e1, a1 = split(e1)
    if e1:
        return None, e1, a1 + w1
    try:
        p = build(c)
    except (KeyError, IndexError, TypeError, AttributeError) as e:
        return None, ["CARD: the prompts cannot be built from this card (%s: %s)" % (type(e).__name__, e)], a1 + w1
    e2, w2 = check_prompts(c, p)
    e2, a2 = split(e2)
    return p, e1 + e2, a1 + a2 + w1 + w2


def requests(c, p):
    a = c["aspect"]
    reqs = []
    for mdl in c.get("sculpt_models", list(SCULPT_MODELS)):
        par = {"model": mdl, "aspect_ratio": a, "prompt": p["sculpt"], "use_unlim": False}
        if mdl == "seedream_5_5":
            par["resolution"] = "2k"
        elif mdl == "recraft_v4_1":
            par["resolution"] = "2k"
            par["model_type"] = "standard"
        else:
            par["quality"] = "2k"
        reqs.append({"step": "1_sculpt", "takes": c.get("sculpt_takes", 2), "params": par})
    if c.get("human_face"):
        reqs.append({"step": "2_face", "takes": 2, "params": {"model": "soul_2", "aspect_ratio": "3:4",
                     "quality": "2k", "prompt": p["face"], "use_unlim": False}})
    for i, m in enumerate(c["materials"], 1):
        if m.get("ref"):  # a swatch already made (for example, shared by one world): nothing to generate
            continue
        reqs.append({"step": "3_swatch_%d" % i, "takes": 1, "params": {"model": "soul_2", "aspect_ratio": "1:1",
                     "quality": "2k", "prompt": p["swatch_%d" % i], "use_unlim": False}})
    mats = dict(("swatch_%d" % i, m) for i, m in enumerate(c["materials"], 1))
    refs = [{"role": "image_references",
             "value": mats[r]["ref"] if r in mats and mats[r].get("ref") else "<job id: %s>" % r}
            for r, _ in ref_order(c)]
    for mode, takes in (("iphone", 3), ("screen_test", 2)):
        reqs.append({"step": "4_final_" + mode, "takes": takes, "params": {
            "model": "seedream_5_5", "aspect_ratio": a, "resolution": "2k",
            "prompt": p["final_" + mode], "medias": refs, "use_unlim": False}})
    return reqs


# ------------------------------------------------------------------ self-test

def _mutations():
    """(name, card file stem, change, error code expected in the check)."""
    def setk(k, v):
        def f(c):
            c[k] = v
        return f

    def app(i, k, v):
        def f(c):
            c["appendages"][i][k] = v
        return f

    def face(k, v):
        def f(c):
            c["face"][k] = v
        return f

    def more_mats(c):
        c["materials"] = c["materials"] + [dict(c["materials"][0], name="extra %d" % i) for i in range(2)]

    return [
        ("no materials", "A", setk("materials", []), "CARD_MISSING:materials"),
        ("five materials", "A", more_mats, "MATERIALS:5"),
        ("banned word", "A", setk("body", "a cinematic slight upright body, two arms"), "BANNED:cinematic"),
        ("face card missing", "A", lambda c: c.pop("face"), "FACE_MISSING"),
        ("face of a famous person", "A", face("who", "woman who looks like a famous actress"), "FACE_REAL_PERSON"),
        ("appendage end without preposition", "A", app(0, "end", "the nape of her neck"), "APPENDAGE_ROOT_END"),
        ("appendage count not a number", "B", app(0, "count", "several"), "APPENDAGE_1_COUNT"),
        ("aspect the final cannot make", "B", setk("aspect", "4:5"), "ASPECT"),
        ("full-length without feet", "A", setk("framing", "full-length"), "FEET_MISSING"),
        ("one wear mark", "B", setk("wear", ["the coat plates are dented"]), "WEAR:1"),
        ("five costume pieces", "B", setk("costume", ["a coat", "a chain", "a sash", "a cap", "a belt"]), "COSTUME:5"),
        ("counts without numbers", "B", setk("counts", "he has arms, hands and horns"), "COUNTS"),
        ("placeholder left", "B", setk("concept", "[CONCEPT]"), "PLACEHOLDER_LEFT"),
        ("unknown mode", "B", setk("mode", "studio"), "MODE"),
        ("unknown sculpt model", "B", setk("sculpt_models", ["midjourney"]), "SCULPT_MODEL"),
        ("forms as text", "B", setk("forms", "shaggy coat"), "TYPE:forms"),
    ]


def self_test():
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "examples")
    cards = sorted(glob.glob(os.path.join(root, "cards", "*.json")))
    pdir = os.path.join(root, "prompts")
    if not cards:
        print("SELF-TEST FAILED: no cards in %s" % os.path.normpath(os.path.join(root, "cards")))
        return 1
    fails, nfiles, loaded = [], 0, {}
    for path in cards:
        with open(path, encoding="utf-8") as fh:
            c = json.load(fh)
        loaded[os.path.basename(path)[0]] = c
        p, errs, _ = run_checks(c)
        if errs:
            fails.append("%s: check errors %s" % (os.path.basename(path), errs))
            continue
        built = files_for(c, p)
        expected = set(os.path.basename(x) for x in glob.glob(os.path.join(pdir, c["id"] + "_*.txt")))
        for name in sorted(set(built) | expected):
            fp = os.path.join(pdir, name)
            if name not in built:
                fails.append("%s: expected file has no built prompt" % name)
            elif not os.path.exists(fp):
                fails.append("%s: built, but no expected file" % name)
            else:
                with open(fp, encoding="utf-8", newline="") as fh:
                    if fh.read() != built[name]:
                        fails.append("%s: text differs" % name)
                    else:
                        nfiles += 1
    nmut = 0
    for name, stem, change, code in _mutations():
        if stem not in loaded:
            continue
        c = copy.deepcopy(loaded[stem])
        change(c)
        try:
            _, errs, _ = run_checks(c, mode="fix")
        except Exception as e:  # a broken card must give a clear error, not a crash
            fails.append("mutation '%s': crashed with %r" % (name, e))
            continue
        if not any(e.startswith(code) for e in errs):
            fails.append("mutation '%s': expected %s, got %s" % (name, code, errs or "OK"))
        else:
            nmut += 1
    if fails:
        print("SELF-TEST FAILED\n- " + "\n- ".join(fails))
        return 1
    print("SELF-TEST OK: %d cards, %d prompt files identical, %d broken cards caught" % (len(cards), nfiles, nmut))
    return 0


# ------------------------------------------------------------------ main

def main(argv):
    args = argv[1:]
    if "--self-test" in args:
        return self_test()
    flags = {"--requests", "--check-only"}
    out_dir = None
    if "--out" in args:
        i = args.index("--out")
        if i + 1 >= len(args) or args[i + 1].startswith("--"):
            print("--out needs a folder\n" + __doc__)
            return 2
        out_dir = args[i + 1]
        args = args[:i] + args[i + 2:]
    cards = [a for a in args if not a.startswith("--")]
    unknown = [a for a in args if a.startswith("--") and a not in flags]
    if len(cards) != 1 or unknown:
        print(__doc__)
        return 2
    try:
        with open(cards[0], encoding="utf-8") as fh:
            c = json.load(fh)
    except (OSError, ValueError) as e:
        print("ERRORS\n- CARD_UNREADABLE: %s" % e)
        return 1
    p, errs, warns = run_checks(c)
    if p is None:
        print("ERRORS\n- " + "\n- ".join(errs))
        if warns:
            print("WARNINGS\n- " + "\n- ".join(warns))
        return 1
    if "--requests" in args:
        print(json.dumps(requests(c, p), indent=1, ensure_ascii=False))
        return 1 if errs else 0
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        for name, text in files_for(c, p).items():
            with open(os.path.join(out_dir, name), "w", encoding="utf-8") as fh:
                fh.write(text)
    if "--check-only" not in args:
        for k, t in p.items():
            print("=== %s (%d words)\n%s\n" % (k, words(t), t))
        print("=== reference order for the final")
        for i, (r, name) in enumerate(ref_order(c), 1):
            print("Image %d = %s (%s)" % (i, r, name))
        print()
    print("ERRORS\n- " + "\n- ".join(errs) if errs else "OK")
    advice = [w[len("ADVICE "):] for w in warns if w.startswith("ADVICE ")]
    warns = [w for w in warns if not w.startswith("ADVICE ")]
    if advice:      # 1.2.5: the rules of taste the card leaves aside; the prompts above are built as the card says
        print("ADVICE (the card is built as written)\n- " + "\n- ".join(advice))
    if warns:
        print("WARNINGS\n- " + "\n- ".join(warns))
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
