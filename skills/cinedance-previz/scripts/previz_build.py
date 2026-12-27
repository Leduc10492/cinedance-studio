#!/usr/bin/env python3
"""Deterministic visual previz generator for CineDance scene specs.

Reads <spec.json> + <id>.resolved.json and writes:
  - <id>.plan.svg      Overhead metric blocking & camera FOV diagram
  - <id>.board.svg     2D storyboard contact sheet
  - <id>.whitebox.py   Self-contained headless Blender 5.x bpy script
  - <id>.previz.html   Unified local preview page
  - (with --blender)   <id>_overview.png and <id>_shot01.png ...

Standard library only. Coordinate convention matches blocking.py:
  +x = right of card view, +y = depth away from card camera
  bearing/facing in degrees clockwise from above: 0 = +y, +90 = +x, -90 = -x
  unit vector = (sin(rad), cos(rad))
"""
import argparse
import glob
import html
import json
import math
import os
import re
import subprocess
import sys

PALETTE = [
    '#4ea8de',  # sky blue
    '#f4a261',  # warm amber
    '#66c2a5',  # mint teal
    '#e76f51',  # terracotta
    '#c084fc',  # soft violet
    '#facc15',  # ochre yellow
]

VIEW_FOV = {
    'ana40': 57.0,
    'ana35': 63.0,
    'ana50': 47.0,
    'ana85': 29.0,
}

HEIGHT_Z = {
    'floor': 0.35,
    'ground': 0.35,
    'low': 0.65,
    'knee': 0.55,
    'waist': 1.05,
    'chest': 1.35,
    'eye': 1.58,
    'shoulder': 1.48,
    'above': 2.20,
    'high': 2.20,
    'top': 2.80,
    'overhead': 2.80,
}


def unit_vec(deg):
    r = math.radians(deg)
    return (math.sin(r), math.cos(r))


def bearing_deg(dx, dy):
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return 0.0
    return math.degrees(math.atan2(dx, dy))


def view_to_fov_deg(view):
    s = str(view or '').strip().lower()
    if s in VIEW_FOV:
        return VIEW_FOV[s]
    m = re.match(r'^(\d+(?:\.\d+)?)', s)
    if m:
        val = float(m.group(1))
        if 4.0 <= val <= 140.0:
            return val
    return 47.0


def fov_to_lens_mm(diag_fov_deg, sensor_diag=43.2666):
    # Full-frame 36x24mm diagonal = 43.2666mm
    half = math.radians(max(4.0, min(140.0, diag_fov_deg))) / 2.0
    lens = sensor_diag / (2.0 * math.tan(half))
    return max(12.0, min(200.0, lens))


def aspect_ratio(aspect_str):
    m = re.match(r'^\s*(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)\s*$', str(aspect_str or '16:9'))
    if not m:
        return 16.0 / 9.0
    w, h = float(m.group(1)), float(m.group(2))
    return (w / h) if h > 0 else 16.0 / 9.0


def default_resolution(aspect_str, base_w=640):
    r = aspect_ratio(aspect_str)
    w = int(round(base_w / 2.0) * 2)
    h = max(180, int(round((w / r) / 2.0) * 2))
    return w, h


def find_latest_resolved(out_dir, spec_id):
    best, bv = None, -1
    for p in glob.glob(os.path.join(out_dir, spec_id + '*.resolved.json')):
        base = os.path.basename(p)[:-len('.resolved.json')]
        if '.blocked' in base or base.endswith('.final') or base.endswith('_en'):
            continue
        m = re.fullmatch(re.escape(spec_id) + r'(?:_v(\d+))?', base)
        if not m:
            continue
        v = int(m.group(1) or 1)
        if v > bv:
            best, bv = p, v
    return best


def esc(text):
    return html.escape(str(text if text is not None else ''), quote=True)


def loc_xy(name, plan):
    if not name or not isinstance(name, str):
        return None
    spots = plan.get('spots') or {}
    if name in spots and spots[name].get('at'):
        at = spots[name]['at']
        return (float(at[0]), float(at[1]))
    marks = plan.get('marks') or {}
    if name in marks and marks[name].get('pts'):
        pts = marks[name]['pts']
        if pts:
            xs = [float(p[0]) for p in pts]
            ys = [float(p[1]) for p in pts]
            return (sum(xs) / len(xs), sum(ys) / len(ys))
    return None


def replay_states(spec, res):
    """Return (cast_order, paths_by_person, shot_states).

    shot_states[i] maps tag -> {'xy': (x, y), 'faces': deg, 'present': bool}
    evaluated at shot midpoint (ts + te) / 2.
    """
    plan = res.get('plan') or {}
    start = plan.get('start') or {}
    cast = list(spec.get('cast') or list((res.get('people') or {}).keys()) or list(start.keys()))
    for k in start:
        if k not in cast:
            cast.append(k)

    init = {}
    for p in cast:
        st = start.get(p) or {}
        xy = tuple(float(v) for v in st['xy']) if st.get('xy') else None
        if xy is None and st.get('beyond'):
            xy = loc_xy(st.get('beyond'), plan)
        init[p] = {
            'xy': xy if xy is not None else (0.0, 0.0),
            'faces': float(st['faces']) if st.get('faces') is not None else 0.0,
            'present': bool(st.get('present', xy is not None)),
        }

    moves = list((spec.get('blocking') or {}).get('moves') or [])
    turns = list((spec.get('blocking') or {}).get('turns') or [])
    moves.sort(key=lambda m: float(m.get('t0', m.get('t', 0.0))))
    turns.sort(key=lambda m: float(m.get('t', m.get('t0', 0.0))))

    def resolve_faces(val, px, py, st_map, fallback=0.0):
        if val is None:
            return fallback
        if isinstance(val, (int, float)):
            return float(val)
        if isinstance(val, str):
            try:
                return float(val)
            except ValueError:
                pass
            if val in st_map:
                tx, ty = st_map[val]['xy']
                return bearing_deg(tx - px, ty - py)
            txy = loc_xy(val, plan)
            if txy is not None:
                return bearing_deg(txy[0] - px, txy[1] - py)
        return fallback

    def state_at(t_query):
        st = {p: dict(v) for p, v in init.items()}
        for m in moves:
            who = m.get('who')
            if who not in st:
                continue
            t0 = float(m.get('t0', m.get('t', 0.0)))
            t1 = float(m.get('t1', t0))
            if t_query < t0:
                continue
            enter_xy = loc_xy(m.get('enter'), plan)
            dest_xy = loc_xy(m.get('to'), plan)
            if m.get('enter'):
                st[who]['present'] = True
                if enter_xy is not None:
                    cur = enter_xy
                else:
                    cur = st[who]['xy']
            else:
                cur = st[who]['xy']

            if dest_xy is not None:
                if t1 > t0 and t_query < t1:
                    u = max(0.0, min(1.0, (t_query - t0) / (t1 - t0)))
                    nxt = (cur[0] + (dest_xy[0] - cur[0]) * u, cur[1] + (dest_xy[1] - cur[1]) * u)
                else:
                    nxt = dest_xy
                dx, dy = dest_xy[0] - cur[0], dest_xy[1] - cur[1]
                if m.get('faces') is not None:
                    st[who]['faces'] = resolve_faces(m['faces'], nxt[0], nxt[1], st, st[who]['faces'])
                elif abs(dx) + abs(dy) > 0.05:
                    st[who]['faces'] = bearing_deg(dx, dy)
                st[who]['xy'] = nxt
            elif m.get('faces') is not None:
                st[who]['faces'] = resolve_faces(m['faces'], cur[0], cur[1], st, st[who]['faces'])
            if m.get('exit') and t_query >= t1:
                st[who]['present'] = False

        for tn in turns:
            who = tn.get('who')
            if who not in st:
                continue
            t_tn = float(tn.get('t', tn.get('t0', 0.0)))
            if t_query < t_tn:
                continue
            px, py = st[who]['xy']
            if tn.get('faces') is not None:
                st[who]['faces'] = resolve_faces(tn['faces'], px, py, st, st[who]['faces'])
            elif tn.get('to') is not None:
                st[who]['faces'] = resolve_faces(tn['to'], px, py, st, st[who]['faces'])
        return st

    # Build character paths over full clip timeline
    paths = {p: [] for p in cast}
    end_t = float(res.get('dur') or spec.get('dur') or 15.0)
    samples = sorted({0.0, end_t} | {
        float(m.get('t1', m.get('t0', m.get('t', 0.0)))) for m in moves
    } | {
        float(m.get('t0', m.get('t', 0.0))) for m in moves if m.get('enter')
    })
    for t_s in samples:
        st = state_at(t_s)
        for p in cast:
            if st[p]['present']:
                xy = st[p]['xy']
                if not paths[p] or math.hypot(xy[0] - paths[p][-1][0], xy[1] - paths[p][-1][1]) > 0.03:
                    paths[p].append(xy)

    shot_states = []
    for sh in res.get('shots') or []:
        ts = float(sh.get('ts', sh.get('start', 0.0)))
        te = float(sh.get('te', sh.get('end', ts + 1.0)))
        t_mid = (ts + te) / 2.0
        st = state_at(t_mid)
        for p in sh.get('present') or []:
            if p in st:
                st[p]['present'] = True
        shot_states.append(st)

    return cast, paths, shot_states


def compute_bounds(plan, paths, setups):
    pts = []
    for m in (plan.get('marks') or {}).values():
        for p in m.get('pts') or []:
            pts.append((float(p[0]), float(p[1])))
    for sp in (plan.get('spots') or {}).values():
        if sp.get('at'):
            pts.append((float(sp['at'][0]), float(sp['at'][1])))
    for s in setups.values():
        if s.get('at'):
            pts.append((float(s['at'][0]), float(s['at'][1])))
    for plist in paths.values():
        pts.extend(plist)
    if not pts:
        return (-2.0, 2.0, 0.0, 4.0)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs) - 1.0, max(xs) + 1.0, min(ys) - 1.0, max(ys) + 1.0)


def short_label(obj, fallback=''):
    if isinstance(obj, dict):
        return str(obj.get('zh') or obj.get('en') or fallback)
    return str(obj or fallback)


def color_map(cast):
    return {p: PALETTE[i % len(PALETTE)] for i, p in enumerate(cast)}


def render_plan_svg(spec, res, cast, paths, shot_states):
    plan = res.get('plan') or {}
    marks = plan.get('marks') or {}
    spots = plan.get('spots') or {}
    setups = plan.get('setups') or {}
    shots = res.get('shots') or []
    card_facing = float(plan.get('card_facing') or 0.0)
    colors = color_map(cast)

    min_x, max_x, min_y, max_y = compute_bounds(plan, paths, setups)
    span_x = max(2.0, max_x - min_x)
    span_y = max(2.0, max_y - min_y)

    canvas_w, canvas_h = 1120, 740
    map_x, map_y, map_w, map_h = 36, 56, 730, 648
    scale = min(map_w / span_x, map_h / span_y)
    cx_w, cy_w = (min_x + max_x) / 2.0, (min_y + max_y) / 2.0
    cx_s, cy_s = map_x + map_w / 2.0, map_y + map_h / 2.0

    def to_svg(x, y):
        return (cx_s + (x - cx_w) * scale, cy_s - (y - cy_w) * scale)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas_w}" height="{canvas_h}" viewBox="0 0 {canvas_w} {canvas_h}">',
        '<defs>',
        '<marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">',
        '<path d="M 0 1 L 10 5 L 0 9 z" fill="#cbd5e1"/></marker>',
        '</defs>',
        '<style>',
        'text { font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", sans-serif; }',
        '</style>',
        f'<rect width="{canvas_w}" height="{canvas_h}" fill="#0f141c"/>',
        f'<rect x="{map_x}" y="{map_y}" width="{map_w}" height="{map_h}" rx="10" fill="#141b26" stroke="#263244" stroke-width="1.5"/>',
        f'<text x="{map_x}" y="34" fill="#f1f5f9" font-size="18" font-weight="600">OVERHEAD BLOCKING &amp; CAMERA PLAN — {esc(res.get("id", spec.get("id")))}</text>',
        f'<text x="{canvas_w - 32}" y="34" text-anchor="end" fill="#94a3b8" font-size="12">{esc(res.get("aspect", spec.get("aspect", "16:9")))} · {esc(res.get("dur", spec.get("dur", "")))}s · {len(shots)} shots · metric (1m grid)</text>',
    ]

    # 1m grid
    gx0 = int(math.floor(min_x))
    gx1 = int(math.ceil(max_x))
    gy0 = int(math.floor(min_y))
    gy1 = int(math.ceil(max_y))
    parts.append('<g clip-path="none">')
    for gx in range(gx0, gx1 + 1):
        sx, _ = to_svg(gx, 0)
        if map_x <= sx <= map_x + map_w:
            parts.append(f'<line x1="{sx:.1f}" y1="{map_y}" x2="{sx:.1f}" y2="{map_y + map_h}" stroke="#1f2937" stroke-width="1"/>')
            parts.append(f'<text x="{sx:.1f}" y="{map_y + map_h - 6}" text-anchor="middle" fill="#64748b" font-size="10">{gx}m</text>')
    for gy in range(gy0, gy1 + 1):
        _, sy = to_svg(0, gy)
        if map_y <= sy <= map_y + map_h:
            parts.append(f'<line x1="{map_x}" y1="{sy:.1f}" x2="{map_x + map_w}" y2="{sy:.1f}" stroke="#1f2937" stroke-width="1"/>')
            parts.append(f'<text x="{map_x + 6}" y="{sy - 4:.1f}" fill="#64748b" font-size="10">{gy}m</text>')
    parts.append('</g>')

    # 1m scale bar
    sb_x, sb_y = map_x + 18, map_y + 22
    parts.append(f'<line x1="{sb_x}" y1="{sb_y}" x2="{sb_x + scale:.1f}" y2="{sb_y}" stroke="#94a3b8" stroke-width="3"/>')
    parts.append(f'<line x1="{sb_x}" y1="{sb_y - 4}" x2="{sb_x}" y2="{sb_y + 4}" stroke="#94a3b8" stroke-width="2"/>')
    parts.append(f'<line x1="{sb_x + scale:.1f}" y1="{sb_y - 4}" x2="{sb_x + scale:.1f}" y2="{sb_y + 4}" stroke="#94a3b8" stroke-width="2"/>')
    parts.append(f'<text x="{sb_x + scale / 2:.1f}" y="{sb_y + 16}" text-anchor="middle" fill="#cbd5e1" font-size="11">1 m</text>')

    # Marks (furniture / landmarks / doors)
    for key, m in marks.items():
        pts = m.get('pts') or []
        kind = m.get('kind', 'point')
        is_exit = bool(m.get('exit'))
        is_low = bool(m.get('low'))
        if kind == 'box' and len(pts) >= 2:
            x0, y0 = float(pts[0][0]), float(pts[0][1])
            x1, y1 = float(pts[1][0]), float(pts[1][1])
            sx0, sy0 = to_svg(min(x0, x1), max(y0, y1))
            sx1, sy1 = to_svg(max(x0, x1), min(y0, y1))
            fill = '#3b3322' if is_low else '#2a3441'
            stroke = '#a18653' if is_low else '#64748b'
            parts.append(f'<rect x="{sx0:.1f}" y="{sy0:.1f}" width="{max(4, sx1 - sx0):.1f}" height="{max(4, sy1 - sy0):.1f}" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
            parts.append(f'<text x="{(sx0 + sx1)/2:.1f}" y="{(sy0 + sy1)/2 + 4:.1f}" text-anchor="middle" fill="#e2e8f0" font-size="11">{esc(key)}</text>')
        elif kind == 'line' and len(pts) >= 2:
            x0, y0 = to_svg(float(pts[0][0]), float(pts[0][1]))
            x1, y1 = to_svg(float(pts[1][0]), float(pts[1][1]))
            parts.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="#64748b" stroke-width="10" stroke-linecap="round"/>')
            parts.append(f'<text x="{(x0 + x1)/2:.1f}" y="{(y0 + y1)/2 - 10:.1f}" text-anchor="middle" fill="#cbd5e1" font-size="11">{esc(key)}</text>')
        elif pts:
            sx, sy = to_svg(float(pts[0][0]), float(pts[0][1]))
            if is_exit:
                parts.append(f'<rect x="{sx - 10:.1f}" y="{sy - 10:.1f}" width="20" height="20" rx="3" fill="#451a03" stroke="#f59e0b" stroke-width="2"/>')
                parts.append(f'<text x="{sx:.1f}" y="{sy + 24:.1f}" text-anchor="middle" fill="#fbbf24" font-size="11" font-weight="600">{esc(key)} (door)</text>')
            else:
                parts.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="9" fill="#1e293b" stroke="#94a3b8" stroke-width="1.5"/>')
                parts.append(f'<text x="{sx:.1f}" y="{sy - 14:.1f}" text-anchor="middle" fill="#cbd5e1" font-size="11">{esc(key)}</text>')

    # Spots
    for key, sp in spots.items():
        at = sp.get('at')
        if not at:
            continue
        sx, sy = to_svg(float(at[0]), float(at[1]))
        parts.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="6" fill="none" stroke="#475569" stroke-width="1" stroke-dasharray="2,2"/>')
        parts.append(f'<text x="{sx:.1f}" y="{sy + 17:.1f}" text-anchor="middle" fill="#64748b" font-size="9">{esc(key)}</text>')

    # Camera FOV wedges & badges
    shots_by_setup = {}
    for sh in shots:
        sid = sh.get('setup')
        if sid:
            shots_by_setup.setdefault(sid, []).append(sh)

    for sid, su in setups.items():
        at = su.get('at')
        if not at:
            continue
        used = shots_by_setup.get(sid, [])
        is_card = bool(su.get('card'))
        if not used and not is_card:
            continue
        world_deg = card_facing + float(su.get('facing') or 0.0)
        sx, sy = to_svg(float(at[0]), float(at[1]))
        fov_d = view_to_fov_deg(used[0].get('view')) if used else 63.0
        half_fov = min(50.0, fov_d * 0.42)
        wedge_len = 2.6 * scale if used else 1.8 * scale
        ux, uy = unit_vec(world_deg)
        lx, ly = unit_vec(world_deg - half_fov)
        rx, ry = unit_vec(world_deg + half_fov)
        wx1, wy1 = sx + lx * wedge_len, sy - ly * wedge_len
        wx2, wy2 = sx + rx * wedge_len, sy - ry * wedge_len
        wedge_fill = 'rgba(56, 189, 248, 0.14)' if used else 'rgba(148, 163, 184, 0.07)'
        wedge_stroke = '#38bdf8' if used else '#475569'
        parts.append(f'<polygon points="{sx:.1f},{sy:.1f} {wx1:.1f},{wy1:.1f} {wx2:.1f},{wy2:.1f}" fill="{wedge_fill}" stroke="{wedge_stroke}" stroke-width="1" stroke-dasharray="4,3"/>')

        # Camera triangle pointing along world_deg
        px_f, py_f = sx + ux * 12, sy - uy * 12
        px_b1, py_b1 = sx - ux * 8 - uy * 7, sy + uy * 8 - ux * 7
        px_b2, py_b2 = sx - ux * 8 + uy * 7, sy + uy * 8 + ux * 7
        badge_col = '#38bdf8' if used else '#64748b'
        parts.append(f'<polygon points="{px_f:.1f},{py_f:.1f} {px_b1:.1f},{py_b1:.1f} {px_b2:.1f},{py_b2:.1f}" fill="{badge_col}" stroke="#0f141c" stroke-width="1.5"/>')
        lbl = f'{sid} (' + ','.join(f'S{sh["n"]}' for sh in used) + ')' if used else f'{sid} (card)'
        parts.append(f'<text x="{sx:.1f}" y="{sy - 16:.1f}" text-anchor="middle" fill="{badge_col}" font-size="11" font-weight="600">{esc(lbl)}</text>')

    # Character paths & final/start markers
    for p in cast:
        col = colors[p]
        plist = paths.get(p) or []
        if len(plist) >= 2:
            d_pts = ' '.join(f'{to_svg(x, y)[0]:.1f},{to_svg(x, y)[1]:.1f}' for x, y in plist)
            parts.append(f'<polyline points="{d_pts}" fill="none" stroke="{col}" stroke-width="2.5" stroke-dasharray="6,4" opacity="0.85" marker-end="url(#arrow)"/>')
        if plist:
            # Draw start dot and mid/end dot
            sx0, sy0 = to_svg(*plist[0])
            parts.append(f'<circle cx="{sx0:.1f}" cy="{sy0:.1f}" r="5" fill="#0f141c" stroke="{col}" stroke-width="2"/>')
            ex, ey = to_svg(*plist[-1])
            parts.append(f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="11" fill="{col}" fill-opacity="0.28" stroke="{col}" stroke-width="2"/>')
            # Facing ray from last shot state if present
            fdeg = None
            for st in reversed(shot_states):
                if st.get(p, {}).get('present'):
                    fdeg = st[p]['faces']
                    break
            if fdeg is not None:
                ux, uy = unit_vec(fdeg)
                parts.append(f'<line x1="{ex:.1f}" y1="{ey:.1f}" x2="{ex + ux * 20:.1f}" y2="{ey - uy * 20:.1f}" stroke="{col}" stroke-width="2.5"/>')
            parts.append(f'<text x="{ex:.1f}" y="{ey - 16:.1f}" text-anchor="middle" fill="{col}" font-size="12" font-weight="700">{esc(p)}</text>')

    # Right legend panel
    lx = 792
    lw = canvas_w - lx - 26
    parts.append(f'<rect x="{lx}" y="{map_y}" width="{lw}" height="{map_h}" rx="10" fill="#141b26" stroke="#263244" stroke-width="1.5"/>')
    ty = map_y + 28
    parts.append(f'<text x="{lx + 18}" y="{ty}" fill="#f8fafc" font-size="13" font-weight="600">CAST</text>')
    ty += 22
    for p in cast:
        col = colors[p]
        name = (res.get('people') or {}).get(p, {}).get('name', p)
        parts.append(f'<circle cx="{lx + 24}" cy="{ty - 4}" r="6" fill="{col}"/>')
        parts.append(f'<text x="{lx + 38}" y="{ty}" fill="#e2e8f0" font-size="12">{esc(p)}  ({esc(name)})</text>')
        ty += 22

    ty += 16
    parts.append(f'<line x1="{lx + 18}" y1="{ty - 8}" x2="{lx + lw - 18}" y2="{ty - 8}" stroke="#263244" stroke-width="1"/>')
    parts.append(f'<text x="{lx + 18}" y="{ty + 14}" fill="#f8fafc" font-size="13" font-weight="600">SHOT LIST</text>')
    ty += 38
    for sh in shots:
        n = sh.get('n')
        ts, te = sh.get('ts', 0), sh.get('te', 0)
        su = sh.get('setup', '-')
        sz = sh.get('size', '-')
        vw = view_to_fov_deg(sh.get('view'))
        ht = sh.get('height', '-')
        parts.append(f'<rect x="{lx + 14}" y="{ty - 16}" width="{lw - 28}" height="42" rx="6" fill="#1c2533"/>')
        parts.append(f'<text x="{lx + 24}" y="{ty}" fill="#38bdf8" font-size="12" font-weight="700">S{n} · {ts}–{te}s</text>')
        parts.append(f'<text x="{lx + lw - 24}" y="{ty}" text-anchor="end" fill="#cbd5e1" font-size="11">Setup {esc(su)}</text>')
        parts.append(f'<text x="{lx + 24}" y="{ty + 18}" fill="#94a3b8" font-size="11">{esc(sz)} · {vw:.0f}° · {esc(ht)} · {esc(sh.get("move", "-"))}</text>')
        ty += 52

    ty += 10
    parts.append(f'<text x="{lx + 18}" y="{map_y + map_h - 38}" fill="#64748b" font-size="10">Solid dot/ring = end position · Hollow = start</text>')
    parts.append(f'<text x="{lx + 18}" y="{map_y + map_h - 22}" fill="#64748b" font-size="10">Dashed line = move path · Wedge = camera FOV</text>')
    parts.append('</svg>')
    return '\n'.join(parts)


def render_board_svg(spec, res, cast):
    shots = res.get('shots') or []
    colors = color_map(cast)
    ar = aspect_ratio(res.get('aspect', spec.get('aspect', '16:9')))

    cols = 2
    rows = max(1, math.ceil(len(shots) / cols))
    card_w = 520
    frame_h = int(round(card_w / max(0.56, min(2.4, ar))))
    frame_h = max(190, min(320, frame_h))
    header_h = 34
    footer_h = 64
    card_h = header_h + frame_h + footer_h
    gap = 24
    pad = 32

    total_w = pad * 2 + cols * card_w + (cols - 1) * gap
    total_h = 68 + pad + rows * card_h + (rows - 1) * gap

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{total_h}" viewBox="0 0 {total_w} {total_h}">',
        '<style>text { font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", sans-serif; }</style>',
        f'<rect width="{total_w}" height="{total_h}" fill="#0f141c"/>',
        f'<text x="{pad}" y="38" fill="#f1f5f9" font-size="19" font-weight="600">STORYBOARD SHEET — {esc(res.get("id", spec.get("id")))}</text>',
        f'<text x="{total_w - pad}" y="38" text-anchor="end" fill="#94a3b8" font-size="12">{esc(res.get("aspect", spec.get("aspect", "16:9")))} · {esc(res.get("dur", spec.get("dur", "")))}s · {len(shots)} shots</text>',
    ]

    size_scale = {
        'extreme_wide': 0.38, 'wide': 0.45, 'full': 0.52, 'long': 0.48,
        'medium_wide': 0.62, 'medium': 0.72, 'waist': 0.76,
        'chest': 0.88, 'mcu': 0.88, 'close': 0.96, 'cu': 0.96, 'extreme_close': 1.0,
    }

    for idx, sh in enumerate(shots):
        r = idx // cols
        c = idx % cols
        x0 = pad + c * (card_w + gap)
        y0 = 60 + r * (card_h + gap)
        fy0 = y0 + header_h
        vw = view_to_fov_deg(sh.get('view'))

        parts.append(f'<rect x="{x0}" y="{y0}" width="{card_w}" height="{card_h}" rx="10" fill="#141b26" stroke="#263244" stroke-width="1.5"/>')
        parts.append(f'<text x="{x0 + 14}" y="{y0 + 22}" fill="#38bdf8" font-size="13" font-weight="700">Shot {sh.get("n")} ({sh.get("ts")}–{sh.get("te")}s)</text>')
        meta = f'Setup {sh.get("setup", "-")} · {sh.get("size", "-")} · {vw:.0f}° · {sh.get("height", "-")} · {sh.get("move", "-")}'
        parts.append(f'<text x="{x0 + card_w - 14}" y="{y0 + 22}" text-anchor="end" fill="#cbd5e1" font-size="11">{esc(meta)}</text>')

        # Frame area
        parts.append(f'<rect x="{x0 + 1}" y="{fy0}" width="{card_w - 2}" height="{frame_h}" fill="#1d2635"/>')
        # Rule of thirds lines + active third highlight
        third = sh.get('third')
        if third == 'left':
            parts.append(f'<rect x="{x0 + 1}" y="{fy0}" width="{card_w / 3:.1f}" height="{frame_h}" fill="#38bdf8" fill-opacity="0.06"/>')
        elif third == 'right':
            parts.append(f'<rect x="{x0 + card_w * 2 / 3:.1f}" y="{fy0}" width="{card_w / 3 - 1:.1f}" height="{frame_h}" fill="#38bdf8" fill-opacity="0.06"/>')
        elif third == 'centre':
            parts.append(f'<rect x="{x0 + card_w / 3:.1f}" y="{fy0}" width="{card_w / 3:.1f}" height="{frame_h}" fill="#38bdf8" fill-opacity="0.06"/>')
        for k in (1, 2):
            tx = x0 + card_w * k / 3.0
            ty = fy0 + frame_h * k / 3.0
            parts.append(f'<line x1="{tx:.1f}" y1="{fy0}" x2="{tx:.1f}" y2="{fy0 + frame_h}" stroke="#475569" stroke-width="0.7" stroke-dasharray="4,4" opacity="0.6"/>')
            parts.append(f'<line x1="{x0}" y1="{ty:.1f}" x2="{x0 + card_w}" y2="{ty:.1f}" stroke="#475569" stroke-width="0.7" stroke-dasharray="4,4" opacity="0.6"/>')

        # Optional foreground held_by bar
        if sh.get('held_by'):
            parts.append(f'<rect x="{x0 + 1}" y="{fy0}" width="30" height="{frame_h}" fill="#090d14" opacity="0.65"/>')

        # Figures ordered left-to-right by shot['order']
        order = list(sh.get('order') or sh.get('present') or [])
        in_frame = sh.get('in_frame') or {}
        sees = sh.get('sees') or {}
        k_sc = size_scale.get(str(sh.get('size') or '').lower(), 0.72)
        if order:
            for j, p in enumerate(order):
                fx = x0 + card_w * (j + 1) / (len(order) + 1)
                role = in_frame.get(p, 'subject')
                op = 0.95 if role == 'subject' else (0.78 if role == 'sharp' else 0.42)
                col = colors.get(p, '#94a3b8')
                head_r = 16 + 18 * k_sc
                body_w = head_r * 2.2
                head_y = fy0 + frame_h * 0.44 - (0.08 * frame_h if role == 'subject' else 0)
                body_top = head_y + head_r + 6
                body_h = max(24, fy0 + frame_h - body_top)
                parts.append(f'<g opacity="{op:.2f}">')
                parts.append(f'<rect x="{fx - body_w / 2:.1f}" y="{body_top:.1f}" width="{body_w:.1f}" height="{body_h:.1f}" rx="{body_w * 0.35:.1f}" fill="{col}"/>')
                parts.append(f'<circle cx="{fx:.1f}" cy="{head_y:.1f}" r="{head_r:.1f}" fill="{col}" stroke="#0f141c" stroke-width="1.5"/>')
                face_lbl = sees.get(p, '')
                parts.append(f'<text x="{fx:.1f}" y="{head_y + 4:.1f}" text-anchor="middle" fill="#0f141c" font-size="10" font-weight="700">{esc(face_lbl)}</text>')
                parts.append(f'<text x="{fx:.1f}" y="{head_y - head_r - 6:.1f}" text-anchor="middle" fill="#f8fafc" font-size="11" font-weight="600">{esc(p)}</text>')
                parts.append('</g>')

        # Footer: dialogue + do_final snippet
        lines = sh.get('lines') or []
        do_txt = short_label(sh.get('do_final'), '')
        if len(do_txt) > 54:
            do_txt = do_txt[:53] + '…'
        ly = fy0 + frame_h + 22
        if lines:
            l0 = lines[0]
            l_str = f'{l0.get("who", "")}: "{l0.get("words", "")}"'
            parts.append(f'<text x="{x0 + 14}" y="{ly}" fill="#fbbf24" font-size="12" font-weight="600">{esc(l_str)}</text>')
            ly += 20
        if do_txt:
            parts.append(f'<text x="{x0 + 14}" y="{ly}" fill="#cbd5e1" font-size="11">{esc(do_txt)}</text>')

    parts.append('</svg>')
    return '\n'.join(parts)


def generate_whitebox_py(spec, res, cast, shot_states, out_dir, width, height):
    spec_id = res.get('id', spec.get('id', 'scene'))
    plan = res.get('plan') or {}
    colors_hex = color_map(cast)

    def hex_to_rgb(h):
        h = h.lstrip('#')
        return tuple(round(int(h[i:i + 2], 16) / 255.0, 3) for i in (0, 2, 4))

    payload = {
        'id': spec_id,
        'out_dir': os.path.abspath(out_dir),
        'width': width,
        'height': height,
        'card_facing': float(plan.get('card_facing') or 0.0),
        'marks': plan.get('marks') or {},
        'setups': plan.get('setups') or {},
        'cast': cast,
        'colors': {p: list(hex_to_rgb(colors_hex[p])) for p in cast},
        'shots': [],
    }
    for sh, st in zip(res.get('shots') or [], shot_states):
        sid = sh.get('setup')
        su = (plan.get('setups') or {}).get(sid) or {}
        if not su.get('at'):
            continue
        subj = sh.get('frame_who') or sh.get('who')
        subj_xy = list(st[subj]['xy']) if subj in st and st[subj].get('present') else None
        payload['shots'].append({
            'n': int(sh.get('n', 0)),
            'setup': sid,
            'cam_xy': [float(su['at'][0]), float(su['at'][1])],
            'cam_z': HEIGHT_Z.get(str(sh.get('height') or '').lower(), 1.45),
            'facing': float(plan.get('card_facing') or 0.0) + float(su.get('facing') or 0.0),
            'lens_mm': round(fov_to_lens_mm(view_to_fov_deg(sh.get('view'))), 2),
            'subject_xy': subj_xy,
            'people': {
                p: {'xy': [round(v['xy'][0], 3), round(v['xy'][1], 3)], 'faces': round(v['faces'], 2), 'present': bool(v['present'])}
                for p, v in st.items()
            },
        })

    # Compute overview room center
    bounds = compute_bounds(plan, {p: [s['people'][p]['xy'] for s in payload['shots'] if p in s['people'] and s['people'][p]['present']] for p in cast}, plan.get('setups') or {})
    payload['bounds'] = list(bounds)

    data_json = json.dumps(payload, ensure_ascii=False, indent=2)
    return f'''#!/usr/bin/env python3
"""Auto-generated Blender 5.x whitebox previz script for CineDance scene `{spec_id}`."""
import json
import math
import os
import bpy
from mathutils import Vector

DATA = json.loads(r"""{data_json}""")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, rgb, roughness=0.75):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def assign_mat(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def add_box(name, cx, cy, cz, sx, sy, sz, mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, cz))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (max(0.05, sx), max(0.05, sy), max(0.05, sz))
    assign_mat(obj, mat)
    return obj


def aim_object(obj, target_xyz):
    direction = Vector(target_xyz) - obj.location
    if direction.length > 1e-4:
        obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def unit_vec(deg):
    r = math.radians(deg)
    return math.sin(r), math.cos(r)


def build_proxy(tag, mat):
    grp = bpy.data.objects.new(f"proxy_{{tag}}", None)
    bpy.context.collection.objects.link(grp)

    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.19, depth=1.42, location=(0.0, 0.0, 0.71))
    body = bpy.context.active_object
    body.name = f"body_{{tag}}"
    assign_mat(body, mat)
    body.parent = grp

    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.12, location=(0.0, 0.0, 1.58))
    head = bpy.context.active_object
    head.name = f"head_{{tag}}"
    assign_mat(head, mat)
    head.parent = grp

    # Forward nose/visor cone along +Y (matches facing=0 deg)
    bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=0.055, radius2=0.0, depth=0.18, location=(0.0, 0.16, 1.58))
    nose = bpy.context.active_object
    nose.name = f"nose_{{tag}}"
    nose.rotation_euler = (math.radians(-90.0), 0.0, 0.0)
    assign_mat(nose, make_mat(f"nose_mat_{{tag}}", (0.95, 0.95, 0.95), 0.5))
    nose.parent = grp
    return grp


def main():
    clear_scene()
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = int(DATA["width"])
    scene.render.resolution_y = int(DATA["height"])
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 16

    world = bpy.data.worlds.new("PrevizWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs[0].default_value = (0.16, 0.19, 0.24, 1.0)
        bg.inputs[1].default_value = 0.85

    # Lighting
    bpy.ops.object.light_add(type="SUN", location=(3.0, -2.0, 6.0))
    sun = bpy.context.active_object
    sun.data.energy = 2.6
    sun.rotation_euler = (math.radians(48.0), 0.0, math.radians(32.0))

    bpy.ops.object.light_add(type="AREA", location=(-2.0, 2.0, 3.8))
    area = bpy.context.active_object
    area.data.energy = 120.0
    area.data.size = 3.0
    aim_object(area, (0.0, 3.0, 0.8))

    min_x, max_x, min_y, max_y = DATA["bounds"]
    cx = (min_x + max_x) / 2.0
    cy = (min_y + max_y) / 2.0
    fw = max(6.0, (max_x - min_x) + 3.0)
    fd = max(6.0, (max_y - min_y) + 3.0)

    floor_mat = make_mat("floor", (0.24, 0.27, 0.32), 0.9)
    add_box("floor", cx, cy, -0.05, fw, fd, 0.1, floor_mat)

    box_low_mat = make_mat("box_low", (0.58, 0.49, 0.34), 0.8)
    box_tall_mat = make_mat("box_tall", (0.45, 0.50, 0.58), 0.8)
    wall_mat = make_mat("wall", (0.38, 0.46, 0.45), 0.85)
    door_mat = make_mat("door", (0.85, 0.58, 0.18), 0.7)

    for key, m in DATA["marks"].items():
        pts = m.get("pts") or []
        kind = m.get("kind", "point")
        is_exit = bool(m.get("exit"))
        is_low = bool(m.get("low"))
        if kind == "box" and len(pts) >= 2:
            x0, y0 = float(pts[0][0]), float(pts[0][1])
            x1, y1 = float(pts[1][0]), float(pts[1][1])
            h = 0.78 if is_low else 1.85
            add_box(f"mark_{{key}}", (x0 + x1) / 2.0, (y0 + y1) / 2.0, h / 2.0, abs(x1 - x0), abs(y1 - y0), h, box_low_mat if is_low else box_tall_mat)
        elif kind == "line" and len(pts) >= 2:
            x0, y0 = float(pts[0][0]), float(pts[0][1])
            x1, y1 = float(pts[1][0]), float(pts[1][1])
            length = math.hypot(x1 - x0, y1 - y0)
            h = 0.92 if is_low else 1.45
            obj = add_box(f"mark_{{key}}", (x0 + x1) / 2.0, (y0 + y1) / 2.0, h / 2.0, length, 0.50, h, wall_mat)
            obj.rotation_euler = (0.0, 0.0, math.atan2(y1 - y0, x1 - x0))
        elif pts:
            x, y = float(pts[0][0]), float(pts[0][1])
            if is_exit:
                add_box(f"door_{{key}}_l", x, y - 0.45, 1.05, 0.12, 0.12, 2.1, door_mat)
                add_box(f"door_{{key}}_r", x, y + 0.45, 1.05, 0.12, 0.12, 2.1, door_mat)
                add_box(f"door_{{key}}_top", x, y, 2.1, 0.16, 1.02, 0.12, door_mat)
            else:
                add_box(f"mark_{{key}}", x, y, 0.65, 0.65, 0.65, 1.3, box_tall_mat)

    proxies = {{}}
    for tag in DATA["cast"]:
        proxies[tag] = build_proxy(tag, make_mat(f"char_{{tag}}", DATA["colors"].get(tag, [0.7, 0.7, 0.7]), 0.6))

    bpy.ops.object.camera_add(location=(cx, min_y - 2.0, 4.5))
    cam = bpy.context.active_object
    cam.data.sensor_width = 36.0
    scene.camera = cam

    out_dir = DATA["out_dir"]
    os.makedirs(out_dir, exist_ok=True)
    sid = DATA["id"]

    # Per-shot renders
    for sh in DATA["shots"]:
        for tag, prx in proxies.items():
            pst = sh["people"].get(tag) or {{"present": False}}
            if pst.get("present"):
                px, py = pst["xy"]
                prx.location = (px, py, 0.0)
                # Clockwise facing deg from +Y -> Blender Z rotation is negative
                prx.rotation_euler = (0.0, 0.0, -math.radians(float(pst.get("faces", 0.0))))
                prx.hide_render = False
                for ch in prx.children:
                    ch.hide_render = False
            else:
                prx.hide_render = True
                for ch in prx.children:
                    ch.hide_render = True

        cx_p, cy_p = sh["cam_xy"]
        cam.location = (cx_p, cy_p, float(sh["cam_z"]))
        cam.data.lens = float(sh["lens_mm"])
        ux, uy = unit_vec(float(sh["facing"]))
        if sh.get("subject_xy"):
            sx, sy = sh["subject_xy"]
            aim_object(cam, (sx, sy, 1.38))
        else:
            aim_object(cam, (cx_p + ux * 3.0, cy_p + uy * 3.0, float(sh["cam_z"])))
        scene.render.filepath = os.path.join(out_dir, f"{{sid}}_shot{{sh['n']:02d}}.png")
        bpy.ops.render.render(write_still=True)

    # Overview render with camera markers
    cam_mat = make_mat("cam_marker", (0.22, 0.74, 0.97), 0.4)
    seen_setups = set()
    for sh in DATA["shots"]:
        st_id = sh["setup"]
        if st_id in seen_setups:
            continue
        seen_setups.add(st_id)
        cx_p, cy_p = sh["cam_xy"]
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.18, radius2=0.0, depth=0.35, location=(cx_p, cy_p, 1.5))
        cm = bpy.context.active_object
        cm.name = f"cam_marker_{{st_id}}"
        ux, uy = unit_vec(float(sh["facing"]))
        cm.rotation_euler = Vector((-ux, -uy, 0.0)).to_track_quat("Z", "Y").to_euler()
        assign_mat(cm, cam_mat)

    span = max(max_x - min_x, max_y - min_y, 4.0)
    cam.location = (cx + span * 0.72, cy - span * 0.85, span * 0.85 + 1.5)
    cam.data.lens = 32.0
    aim_object(cam, (cx, cy, 0.8))
    scene.render.filepath = os.path.join(out_dir, f"{{sid}}_overview.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
'''


def render_html(spec, res, rendered_pngs):
    sid = res.get('id', spec.get('id', 'scene'))
    shots = res.get('shots') or []
    cards = []
    if rendered_pngs:
        if os.path.basename(rendered_pngs[0]).endswith('_overview.png'):
            ov = os.path.basename(rendered_pngs[0])
            cards.append(f'<div class="card"><h3>Overview (3D Whitebox)</h3><img src="{esc(ov)}" alt="overview"/></div>')
        for sh in shots:
            fn = f'{sid}_shot{int(sh["n"]):02d}.png'
            if any(os.path.basename(p) == fn for p in rendered_pngs):
                vw = view_to_fov_deg(sh.get('view'))
                lines = ' / '.join(f'{l.get("who", "")}: "{l.get("words", "")}"' for l in (sh.get('lines') or []))
                cards.append(
                    f'<div class="card">'
                    f'<h3>Shot {sh["n"]} ({sh["ts"]}–{sh["te"]}s) · Setup {esc(sh.get("setup"))} · {esc(sh.get("size"))} · {vw:.0f}°</h3>'
                    f'<img src="{esc(fn)}" alt="shot {sh["n"]}"/>'
                    f'{f"<p class=line>{esc(lines)}</p>" if lines else ""}'
                    f'<p>{esc(short_label(sh.get("do_final"), ""))}</p>'
                    f'</div>'
                )
    wb_section = ''
    if cards:
        wb_section = f'<h2>Blender 3D Whitebox Renders</h2><div class="grid">{"".join(cards)}</div>'

    return f'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<title>CineDance Previz — {esc(sid)}</title>
<style>
  body {{ background: #0b0f16; color: #e2e8f0; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif; margin: 24px auto; max-width: 1180px; padding: 0 20px; }}
  h1 {{ font-size: 22px; margin-bottom: 6px; }}
  h2 {{ font-size: 16px; color: #38bdf8; margin-top: 28px; border-bottom: 1px solid #1e293b; padding-bottom: 6px; }}
  .meta {{ color: #94a3b8; font-size: 13px; margin-bottom: 20px; }}
  img, object {{ max-width: 100%; border-radius: 8px; border: 1px solid #263244; background: #141b26; display: block; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; }}
  .card {{ background: #141b26; border: 1px solid #263244; border-radius: 10px; padding: 12px; }}
  .card h3 {{ font-size: 13px; margin: 0 0 8px; color: #cbd5e1; }}
  .card p {{ font-size: 12px; color: #94a3b8; margin: 8px 0 0; }}
  .card p.line {{ color: #fbbf24; font-weight: 600; }}
</style>
</head>
<body>
<h1>CineDance Previz — {esc(sid)}</h1>
<div class="meta">{esc(res.get("aspect", spec.get("aspect", "16:9")))} · {esc(res.get("dur", spec.get("dur", "")))}s · {len(shots)} shots</div>
<h2>Overhead Blocking &amp; Camera Plan</h2>
<img src="{esc(sid)}.plan.svg" alt="overhead plan"/>
<h2>2D Storyboard Sheet</h2>
<img src="{esc(sid)}.board.svg" alt="storyboard sheet"/>
{wb_section}
</body>
</html>
'''


def parse_res(res_str, aspect_str):
    if res_str:
        m = re.match(r'^(\d+)x(\d+)$', res_str.strip().lower())
        if not m:
            raise ValueError(f'Invalid --res format: {res_str} (expected WxH, e.g. 640x360)')
        return int(m.group(1)), int(m.group(2))
    return default_resolution(aspect_str, 640)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Generate SVG and optional Blender whitebox previz from CineDance spec + resolved.json')
    ap.add_argument('spec', help='Path to scene spec JSON')
    ap.add_argument('--resolved', default=None, help='Path to resolved.json (default: latest in <spec_dir>/out/)')
    ap.add_argument('--out', default=None, help='Output directory (default: <spec_dir>/out/previz)')
    ap.add_argument('--blender', action='store_true', help='Render 3D whitebox PNG frames using headless Blender')
    ap.add_argument('--blender-bin', default='blender', help='Blender binary path or name (default: blender)')
    ap.add_argument('--res', default=None, help='Render resolution WxH (default: derived from spec aspect)')
    ap.add_argument('--skip-render', action='store_true', help='Write .whitebox.py without calling Blender')
    args = ap.parse_args(argv)

    spec_path = os.path.abspath(args.spec)
    if not os.path.isfile(spec_path):
        sys.stderr.write(f'ERROR: spec not found: {spec_path}\n')
        return 2
    with open(spec_path, encoding='utf-8-sig') as f:
        spec = json.load(f)

    spec_dir = os.path.dirname(spec_path)
    spec_id = spec.get('id') or os.path.splitext(os.path.basename(spec_path))[0]
    resolved_path = os.path.abspath(args.resolved) if args.resolved else find_latest_resolved(os.path.join(spec_dir, 'out'), spec_id)
    if not resolved_path or not os.path.isfile(resolved_path):
        sys.stderr.write(f'ERROR: resolved.json not found for `{spec_id}`. Run `g40.py build {spec_path}` first.\n')
        return 2
    with open(resolved_path, encoding='utf-8-sig') as f:
        res = json.load(f)

    out_dir = os.path.abspath(args.out) if args.out else os.path.join(spec_dir, 'out', 'previz')
    os.makedirs(out_dir, exist_ok=True)
    out_id = res.get('id') or spec_id

    try:
        width, height = parse_res(args.res, res.get('aspect', spec.get('aspect', '16:9')))
    except ValueError as e:
        sys.stderr.write(f'ERROR: {e}\n')
        return 2

    cast, paths, shot_states = replay_states(spec, res)

    plan_svg = os.path.join(out_dir, f'{out_id}.plan.svg')
    with open(plan_svg, 'w', encoding='utf-8') as f:
        f.write(render_plan_svg(spec, res, cast, paths, shot_states))

    board_svg = os.path.join(out_dir, f'{out_id}.board.svg')
    with open(board_svg, 'w', encoding='utf-8') as f:
        f.write(render_board_svg(spec, res, cast))

    wb_py = os.path.join(out_dir, f'{out_id}.whitebox.py')
    with open(wb_py, 'w', encoding='utf-8') as f:
        f.write(generate_whitebox_py(spec, res, cast, shot_states, out_dir, width, height))

    rendered_pngs = []
    if args.blender and not args.skip_render:
        cmd = [args.blender_bin, '--background', '--python', wb_py]
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if r.returncode != 0:
            sys.stderr.write(f'ERROR: Blender failed (exit {r.returncode}):\n{r.stdout[-2000:]}\n')
            return r.returncode
        expected = [os.path.join(out_dir, f'{out_id}_overview.png')]
        for sh in res.get('shots') or []:
            expected.append(os.path.join(out_dir, f'{out_id}_shot{int(sh["n"]):02d}.png'))
        missing = [p for p in expected if not os.path.isfile(p) or os.path.getsize(p) == 0]
        if missing:
            sys.stderr.write(f'ERROR: Blender did not produce expected renders: {missing}\n{r.stdout[-2000:]}\n')
            return 1
        rendered_pngs = expected

    html_path = os.path.join(out_dir, f'{out_id}.previz.html')
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(render_html(spec, res, rendered_pngs))

    print(f'PREVIZ OK: {out_dir}')
    print(f'  plan:     {plan_svg}')
    print(f'  board:    {board_svg}')
    print(f'  whitebox: {wb_py}')
    print(f'  html:     {html_path}')
    if rendered_pngs:
        print(f'  renders:  {len(rendered_pngs)} PNG files')
    return 0


if __name__ == '__main__':
    sys.exit(main())
