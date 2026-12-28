"""Convert a CineDance build to a portable, network-free Three.js review page."""

import base64
import copy
import hashlib
import html
import json
import math
from pathlib import Path

from action_preview import text

RUNTIME = Path(__file__).with_name("three")


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def load(path):
    if not path:
        return {}
    record = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    require(isinstance(record, dict), f"expected an object in {path}")
    return record


def vec(v, n=3):
    require(
        isinstance(v, (tuple, list))
        and len(v) == n
        and all(isinstance(k, (int, float)) and math.isfinite(k) for k in v),
        f"expected {n} finite coordinates, got {str(v)[:70]}",
    )
    return list(v)


def timeline(spec, resolved, performance):
    """Opt in to original sub-second cuts only for a 1:1 authored beat list."""
    require(performance.get("clip", spec["id"]) == spec["id"], "performance belongs to a different clip")
    if performance.get("timing", "resolved") == "resolved":
        return resolved
    require(performance["timing"] == "authored", "timing must be resolved or authored")
    r = copy.deepcopy(resolved)
    beats = spec.get("beats", [])
    require(
        len(beats) == len(r["shots"]) and spec.get("cuts", "authored") == "authored",
        "authored timing needs one beat per resolved shot",
    )
    t = 0.0
    for beat, sh in zip(beats, r["shots"]):
        length = float(beat["t"])
        require(
            length > 0 and sh.get("type") == beat.get("type") and beat.get("who") == sh.get("who"),
            "authored beat order differs from resolved shots",
        )
        sh["ts"] = sh["start"] = t
        t = round(t + length, 8)
        sh["te"] = sh["end"] = t
    require(abs(t - r["dur"]) < 1e-5, "authored durations must sum to the clip duration")
    return r


def validate_edits(edits, scene):
    if not edits:
        return
    require(edits.get("source") == scene["source"], "camera edits do not match this build or performance")
    require(isinstance(edits.get("shots"), dict), "expected a saved camera edits file")
    ids = {s["id"] for s in scene["shots"]}
    for key, change in edits["shots"].items():
        require(key in ids and isinstance(change, dict), "unknown camera edit")
        require(
            change.get("status", "") in ("", "ok", "fix") and isinstance(change.get("note", ""), str),
            "bad shot status or note",
        )
        if "cam" not in change:
            continue
        validate_camera(change["cam"])


def validate_camera(c):
    require(
        c["ease"] in ("linear", "inOut", "in", "out", "whip", "hold") and c["path"] in ("arc", "line"),
        "unknown camera ease or path",
    )
    for frame in [c["a"], c["b"]]:
        require(
            0 < frame["fov"] < 180
            and math.isfinite(frame.get("roll", 0))
            and math.dist(vec(frame["p"]), vec(frame["t"])) > 0.001,
            "invalid camera pose",
        )


def validate_animation(perf, cast, dur):
    names = set(cast)
    require(
        isinstance(perf.get("boxes", []), list) and isinstance(perf.get("actors", {}), dict),
        "expected boxes list and actors object",
    )
    if "mapView" in perf:
        vec(perf["mapView"]["center"], 2)
        require(perf["mapView"]["half"] > 0, "invalid map scale")
    for rod in perf.get("rods", []):
        vec(rod["a"])
        vec(rod["b"])
        require(rod["radius"] > 0, "rod radius must be positive")
    for b in perf.get("boxes", []):
        require(
            isinstance(b["name"], str) and b["name"] and b["name"] != "room" and b["name"] not in names,
            "duplicate object name",
        )
        names.add(b["name"])
        if "rotation" in b:
            vec(b["rotation"])
        require(min(vec(b["size"])) > 0, "object size must be positive")
        if not b.get("keys"):
            vec(b["center"])
        validate_keys(b.get("keys", []), dur, False)
    for tag, settings in perf.get("actors", {}).items():
        require(isinstance(settings, dict), "actor settings must be objects")
        require(tag in cast, "unknown performer " + tag)
        if "keys" in settings:
            require(len(settings["keys"]) >= 2 and settings["side"] in (-1, 1), "invalid joint rig")
            validate_keys(settings["keys"], dur, True)
    for item in list(perf.get("actors", {}).values()) + perf.get("boxes", []):
        for curve in item.get("curves", {}).values():
            prev = -1
            for sample in curve:
                t, _ = vec(sample, 2)
                require(prev < t <= dur and t >= 0, "curve times must increase inside the clip")
                prev = t
    return names


def validate_keys(keys, dur, joints):
    prev = -1
    for key in keys:
        require(0 <= key["t"] <= dur and key["t"] > prev, "key times must increase inside the clip")
        prev = key["t"]
        if joints:
            for j in "head neck hip shL shR elL elR haL haR knL knR ftL ftR".split():
                vec(key["joints"][j])
        else:
            vec(key["center"])


def camera(sh, actors, plan, override, heights, lens_for):
    """CineDance card XYZ to Three.js X,Z,-Y. Preserve camera position before guessing a setup."""
    tag = sh.get("frame_who") or sh.get("who")
    visible = [k for k, a in actors.items() if a["present"]]
    if tag not in visible:
        tag = next(iter(visible), None)
    setup = plan.get("setups", {}).get(sh.get("setup")) or {}
    target = actors[tag]["xy"] if tag else [0.0, 0.0]
    at = setup.get("at")
    height = heights.get(sh.get("height"), 1.58)
    focal = float(override.get("mm", lens_for(sh.get("view"))))
    require(1 < focal < 2000, "invalid focal length")
    size = sh.get("size")
    aim = (
        1.56
        if size in ("close", "face", "extreme_close", "chest")
        else (
            1.16
            if size in ("insert", "detail", "hands")
            else 0.98
            if size in ("full", "wide", "long")
            else 1.35
        )
    )
    if not at or math.dist(at, target) < 0.08:
        yaw = math.radians(float(setup.get("facing", 0)))
        distance = max(0.4, (1.8 if aim < 1.1 else 0.42 if aim > 1.5 else 0.95) * focal / 21)
        at = [target[0] - math.sin(yaw) * distance, target[1] - math.cos(yaw) * distance]
    eye = vec(override.get("from", [*at, override.get("height", height)]))
    look = vec(override.get("look", [*target, aim]))
    if not tag and "look" not in override:
        yaw = math.radians(float(setup.get("facing", 0)))
        look = [eye[0] + 3 * math.sin(yaw), eye[1] + 3 * math.cos(yaw), 1.3]
    end = eye[:]
    move = str(sh.get("move", ""))
    if "push" in move or "pull" in move:
        k = -0.1 if "pull" in move else 0.1
        end = [x + (y - x) * k for x, y in zip(eye, look)]

    def pose(p, t, lens):
        x, y, z = vec(p)
        u, v, w = vec(t)
        require(math.dist(p, t) > 0.001 and 1 < lens < 2000, "camera and target must be distinct")
        return dict(p=[x, z, -y], t=[u, w, -v], mm=lens)

    return dict(
        a=pose(eye, look, focal),
        b=pose(override.get("end", end), override.get("endLook", look), override.get("endMm", focal)),
        ease="inOut",
        path="line",
    ), tag


def follow_subject(cam, sh, tag, state_at, times, frame):
    """Aim at the moving performer. Only widen an inferred lens, never a director's key."""
    size = sh.get("size")
    height, coverage = {
        "close": (1.62, 0.48),
        "face": (1.64, 0.38),
        "extreme_close": (1.64, 0.32),
        "chest": (1.53, 0.73),
        "medium": (1.39, 1.05),
        "full": (0.92, 2.0),
        "wide": (0.96, 2.6),
        "long": (0.94, 2.3),
        "insert": (1.17, 0.5),
        "detail": (1.17, 0.48),
    }.get(size, (1.43, 1.02))
    aspect = frame["w"] / frame["h"]
    start, end = sh["start"], sh["end"]
    samples = sorted({start, end} | {t for t in times if start < t < end})
    track = []
    for t in samples:
        a = state_at(t)[tag]
        if a["present"]:
            x, y = a["xy"]
            track.append([t - start, x, height, -y])
    if not track:
        return []
    for k, t in [("a", track[0]), ("b", track[-1])]:
        cam[k]["t"] = t[1:]
    cap = cam["a"]["mm"]
    for t, x, y, z in track:
        k = (t - start) / (end - start)
        eye = [a + (b - a) * k for a, b in zip(cam["a"]["p"], cam["b"]["p"])]
        distance = math.dist(eye, [x, y, z])
        cap = min(cap, 36 * distance / (max(1, aspect) * coverage))
    for k in ("a", "b"):
        cam[k]["mm"] = max(10, cap)
    return track if any(t[1:] != track[0][1:] for t in track) else []


def build(spec, res, perf, edits, state_at, shot_states, heights, lens_for, frame):
    plan, dur = res.get("plan") or {}, res["dur"]
    actors = {k: [] for k in state_at(0)}
    require(dur > 0 and res.get("shots"), "expected timed shots")
    names = validate_animation(perf, actors, dur)
    times = {0.0, float(dur)}
    for kind in ["moves", "turns"]:
        for action in (spec.get("blocking") or {}).get(kind, []):
            for field in ("t", "t0", "t1"):
                if field in action:
                    t = float(action[field])
                    if 0 <= t <= dur:
                        times.update([max(t - 0.00001, 0.0), t])
    for t in sorted(times):
        for tag, a in state_at(t).items():
            actors[tag].append([t, *a["xy"], a["faces"], bool(a["present"])])
    shots, bounds = [], []
    overrides = perf.get("cameras", {})
    require(set(overrides) <= {str(sh["n"]) for sh in res["shots"]}, "unknown camera number")
    for sh, st in zip(res["shots"], shot_states):
        ov = overrides.get(str(sh["n"]), {})
        cam, subject = camera(sh, st, plan, ov, heights, lens_for)
        follow = follow_subject(cam, sh, subject, state_at, times, frame) if subject and not ov else []
        focus = ov.get("subject", subject)
        require(focus is None or focus in names, "unknown subject " + str(focus))
        if "pose" in ov:
            custom = ov["pose"]
            validate_camera(custom)
            cam = custom
        bounds.extend((p["p"][0], p["p"][2]) for p in (cam["a"], cam["b"]))
        shots.append(
            dict(
                id="s%02d" % sh["n"],
                setup=sh.get("setup"),
                start=sh["start"],
                end=sh["end"],
                picture=ov.get("label")
                or " · ".join(str(sh[k]) for k in ("setup", "who", "size") if sh.get(k)),
                action=text(sh.get("do_final")),
                follow=follow,
                auto=not ov,
                subjects=[focus] if focus else [],
                cam=cam,
            )
        )
    for keys in actors.values():
        bounds.extend((x, -y) for _, x, y, _, visible in keys if visible)
    xx, zz = zip(*bounds)
    center = [(max(xx) + min(xx)) / 2, (max(zz) + min(zz)) / 2]
    half = max(1.9, (max(xx) - min(xx)) * 0.98, (max(zz) - min(zz)) * 0.68)
    stage = dict(
        id=spec["id"],
        bundle=res.get("bundle", 1),
        frame=frame,
        dur=dur,
        marks=plan.get("marks") or {},
        actors=actors,
        shots=shots,
        performance=perf,
        mapView=perf.get("mapView", dict(center=center, half=half)),
    )
    # Bind camera deltas to their source, independent of render size and frame rate.
    source = json.dumps([spec, res, perf], sort_keys=True, ensure_ascii=False, allow_nan=False)
    stage["source"] = hashlib.sha256(source.encode()).hexdigest()
    validate_edits(edits, stage)
    stage["edits"] = edits
    return stage


def webpage(stage):
    """Use import maps so the HTML also opens from file://, with no server or external font/CDN."""
    imports = {}

    def module(name, code):
        imports[name] = "data:text/javascript;base64," + base64.b64encode(code.encode()).decode()

    for name in ("core", "module"):
        code = (RUNTIME / "vendor" / ("three." + name + ".min.js")).read_text()
        module(
            "three" if name == "module" else "three/core", code.replace("./three.core.min.js", "three/core")
        )
    for f in sorted(RUNTIME.glob("*.js")):
        module("cd/" + f.name, f.read_text().replace("from './", "from 'cd/"))
    data = json.dumps(stage, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    module("cd/stage.js", "export const stage = JSON.parse(" + json.dumps(data) + ");")
    template = (RUNTIME / "review.html").read_text()
    terms = "\n".join(
        (RUNTIME / path).read_text() for path in ("VARG-LICENSE.txt", "vendor/THREE-LICENSE.txt")
    )
    template = template.replace("</body>", "<!--\n" + terms + "\n--></body>")
    return template.replace("@@IMPORTS@@", json.dumps(dict(imports=imports))).replace(
        "@@ID@@", html.escape(stage["id"])
    )


def check_source(spec, resolved_path):
    """Match the scene compiler's canonical JSON stamp when one is available."""
    resolved_path = Path(resolved_path)
    if not resolved_path.name.endswith(".resolved.json"):
        return
    stamp = resolved_path.with_name(resolved_path.name[: -len(".resolved.json")] + ".spec.md5")
    if stamp.is_file():
        expected = stamp.read_text().split()[0] if stamp.stat().st_size else ""
        raw = json.dumps(spec, sort_keys=True, ensure_ascii=False).encode()
        require(
            hashlib.md5(raw).hexdigest() == expected, "spec changed since g40 build, rebuild scene first"
        )


def revision(folder, spec, res, perf, edits, stage):
    """Save a proposal only. Quantize only the fields supported by the scene compiler."""
    spec, perf = copy.deepcopy(spec), copy.deepcopy(perf)
    beats = spec.get("beats", [])
    require(
        len(beats) == len(stage["shots"])
        and all(
            b.get("who") == row.get("who") and b.get("type") == row.get("type")
            for b, row in zip(beats, res["shots"])
        ),
        "revisions require 1:1 authored beats",
    )
    require(isinstance(spec.get("place"), dict), "camera revision requires a local place definition")
    cameras = perf.setdefault("cameras", {})
    setups = spec["place"].setdefault("setups", {})
    changed = []
    for i, shot in enumerate(stage["shots"]):
        entry = edits.get("shots", {}).get(shot["id"], {})
        if not entry.get("cam"):
            continue
        cam = entry["cam"]
        # Keep the exact start/end pose, roll, easing and path outside the text prompt.
        ov = cameras.setdefault(str(res["shots"][i]["n"]), {})
        ov["pose"] = cam
        a = cam["a"]
        x, z, ny = a["p"]
        u, _, nv = a["t"]
        key = shot["setup"]
        if key not in setups or sum(s["setup"] == key for s in stage["shots"]) > 1:
            key = next((letter for letter in "ABCDE" if letter not in setups), None)
        require(key, "no free setup for the revised shot, use --edits for preview only")
        desc = dict(setups.get(shot["setup"], {}))
        desc.pop("card", None)
        desc.update(at=[x, -ny], facing=round(math.degrees(math.atan2(u - x, ny - nv)), 3))
        setups[key] = desc
        aspect = stage["frame"]["w"] / stage["frame"]["h"]
        lens = 18 / (math.tan(math.radians(a["fov"]) / 2) * max(1, aspect))
        angle = math.degrees(2 * math.atan(43.2666 / (2 * lens)))
        height = {"knee": 0.55, "hip": 1.0, "chest": 1.35, "shoulder": 1.48, "eye": 1.58, "above": 2.20}
        force = beats[i].setdefault("force", {})
        force.update(
            setup=key,
            height=min(height, key=lambda k: abs(height[k] - z)),
            view=str(min([10, 18, 29, 47, 63, 84, 107], key=lambda k: abs(k - angle))),
        )
        changed.append(shot["id"])
    require(changed, "no changed camera keys")
    path = Path(folder)
    path.mkdir(parents=True, exist_ok=False)
    for name, data in [("spec", spec), ("performance", perf)]:
        (path / (name + ".json")).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    print(
        "  revision:", path, " ".join(changed), "(review before rebuilding, full poses in performance.json)"
    )
