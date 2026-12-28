---
name: cinedance-previz
description: CineDance Studio · 从已构建的场景 spec.json 和 resolved.json 导出 SVG 机位图、动作分镜、动态走位对照及 HTML 预览，按需渲染 Blender 白盒检查遮挡和视线。
---

# cinedance-previz

Turns `spec.json` + `out/<id>.resolved.json` (the exact geometry already computed by `cinedance-scene`) into fast, deterministic pre-visualization artifacts before you pay for video generation.

## 动作分镜与走位对照

先打开 `out/previz/<id>.previz.html`。点击画面、切点或动作秒数可定位，展开动作与运镜可检查听者反应、道具与收尾。两版使用同一米制比例和时间轴，按角色筛选可核对路径。导出 `<id>.action.json` 保存时间、路径、矩形交叉和画板摘要。

```sh
python3 -I <plugin_root>/skills/cinedance-previz/scripts/previz_build.py clip01.json --previous ../previous/clip01.json --sheet storyboard.png --columns 2
```

- `--previous` 选同一场戏的旧版规格，旧版需有自己的 out 目录。省略时只播放本轮。
- 画稿选填。用 `--sheet` 指定等格、从左到右再从上到下排列的画稿，或 `--frames` 指向每镜一张 shot01.png、shot02.jpg 等文件的目录。支持本地 PNG、JPEG、WebP，每张上限 24 MiB。图片会嵌入 SVG 与 HTML，分享时注意画稿权限。
- 没有画稿时明确展示机位示意。画稿表达构图意图，不能证明几何正确或成片通过。全程本地，不调用生图服务。路径按人物中心和移动时间直线插值，红线标明进入矩形布景的线段，不包含人体体积或遮挡判定。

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
