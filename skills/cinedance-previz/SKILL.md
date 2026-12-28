---
name: cinedance-previz
description: CineDance Studio · 按需制作可调机位的 Three.js 三维预演，检查走位、道具交接和切点，导出 MP4、机位表或 Blender 白盒。仅写提示词时保持快速模式。
---

# 三维预演

用户要求预演、看走位、改机位、导出预览或做生成前的动态参考时使用。只要创意、分镜文字或提示词时继续用 Direct / Compiler 快速模式，不启动三维流程。

## 先看动作

1. 复用本场的场景规格和同版构建。缺少构建时用 cinedance-scene 的 `python3 -IB scripts/g40.py build 场景.json`。核对角色、时长、方向、切点和镜头主体，保留原始素材标签。无需先画手绘分镜。
2. 用本技能的 `scripts/previz_build.py`。默认输出可双击打开的三维审片器。用户要看实际效果、连续动作或短片时加 `--movie`，检查每镜起中末和动作交接帧。
3. 移动和转身读取 blocking。普通场景使用灰模和自动取景。需要特定动作、手指接触、细微视线、精确镜头或场景几何时，按 [表演层与机位](references/three.md) 编写本场独立的 performance.json，再加 `--performance performance.json`。只画用户要求的动作。检查未在场、出画、遮挡、穿模和时序，按画面修正。
4. 交付 `out/previz/<id>.3d.html`、动态文件或关键帧，并说明哪些是估计。出现机位调整时导出修改文件，用 `--edits 修改.json` 重放。需要同步场景时用 `--revision 新目录`，保留原稿。用户确认后采用新稿。独立审批、上传、付费生成按用户要求另行执行。

```sh
python3 -IB <plugin_root>/skills/cinedance-previz/scripts/previz_build.py 场景.json
python3 -IB <plugin_root>/skills/cinedance-previz/scripts/previz_build.py 场景.json --movie --fps 24 --res 1280x720
```

## 运行与兼容

- 生成页面只用 Python 3.9+ 标准库，打开需要支持 WebGL 2 的浏览器。脚本随包携带 Three.js，不访问 CDN。MP4 另需 Chrome 或 Chromium 与 FFmpeg。可设 `CHROME` 指向浏览器可执行文件。
- `--resolved 文件` 指向指定构建，默认取 out/ 下本片最新 resolved.json。`--out 目录` 可另存。保留 <id>.action.json 与构建版本，<id>.stage.json 保存本轮三维参数。
- `<id>.previz.html` 汇总三维预演、俯视机位图、动作卡和走位对照。`--previous 旧规格.json` 对照同场旧版路径，旧场景须有自己的 out/。红线表示中心路径穿过矩形布景。角色体积、眼神和实际遮挡需看画面。
- `--plan-only` 仅输出原有轻量走位预览和白盒脚本。`--sheet 图.png --columns 2` 或 `--frames 目录` 选配已有画稿，每镜一张 shot01.png、shot02.jpg 等，单图上限 24 MiB。用户提供的画稿会嵌入页面。
- `--blender` 用 Blender 5.x 输出各镜白盒 PNG 和总览。用 `--blender-bin 路径` 指定可执行文件。`--skip-render` 仅写白盒脚本。Blender 白盒依据场景构建检查空间，不含 Three.js 表演层或编辑器的镜头曲线。
