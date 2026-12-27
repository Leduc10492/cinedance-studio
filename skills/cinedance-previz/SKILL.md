---
name: cinedance-previz
description: CineDance Studio · 从已构建的场景 spec.json 和 resolved.json 导出 SVG 机位图、分镜卡及 HTML 预览，按需渲染 Blender 白盒检查遮挡和视线。
---

# cinedance-previz

Turns `spec.json` + `out/<id>.resolved.json` (the exact geometry already computed by `cinedance-scene`) into fast, deterministic pre-visualization artifacts before you pay for video generation.

## Two Tiers

| Tier | Output | When to use |
|---|---|---|
| **SVG (default, instant)** | `<id>.plan.svg` (overhead metric blocking & camera FOV wedges), `<id>.board.svg` (2D storyboard contact sheet), `<id>.previz.html`, plus generated `<id>.whitebox.py` | Almost every scene after `g40.py build`: catch crossed axes, bad sightlines, crowded framing, and pacing issues in seconds. |
| **Blender Whitebox (`--blender`)** | Headless Blender 5.x renders of `<id>_overview.png` + `<id>_shot01.png` ... using real focal lengths, heights, props, and facing-coded proxy figures | Complex rooms, tight interiors, wide lenses, multi-character staging, fights, or long takes. Keep whitebox strictly geometric (space, camera, FOV, facing) — no skeletal animation. |

## Usage

```bash
# Fast SVG + HTML + Blender script (no rendering)
python3 -I <plugin_root>/skills/cinedance-previz/scripts/previz_build.py <spec.json>

# Also render headless Blender 3D whitebox frames
python3 -I <plugin_root>/skills/cinedance-previz/scripts/previz_build.py <spec.json> --blender [--res 640x360]
```

Options:
- `--resolved PATH`: specify a `resolved.json` explicitly (default: latest `<id>_vN.resolved.json` or `<id>.resolved.json` in `<spec_dir>/out/`).
- `--out DIR`: output folder (default: `<spec_dir>/out/previz`).
- `--blender`: invoke `blender --background --python <id>.whitebox.py` to render PNG frames.
- `--blender-bin PATH`: Blender executable (default: `blender`).
- `--res WxH`: override render resolution (default: derived from spec `aspect`, ~640px wide).
- `--skip-render`: generate `.whitebox.py` without invoking Blender even if `--blender` is passed.

Requires `g40.py build <spec.json>` to have been run first so `resolved.json` exists. Standard library only; `--blender` requires Blender on `$PATH` (or via `--blender-bin`).
