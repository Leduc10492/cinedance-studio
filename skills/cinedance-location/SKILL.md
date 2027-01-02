---
name: cinedance-location
description: CineDance Studio 场景设计。融合 Joey Scenecraft v2 的生活痕迹、材质和多角度构图，保留场景卡、空间平面图、机位及主光。按需制作 Seedplate v1 粗颗粒外观、人物入景或场景变体。
metadata:
  version: 1.7.0
---

# cinedance-location

**Higgsfield in ChatGPT / Codex.** For a request involving generation, use the current tool schema. Check model constraints with `models_get` and use `estimate_image_cost` or `estimate_video_cost` with `params` for pricing. Reference URLs in estimates can upload media. Respect the user’s upload and spending scope. A file, example or project note alone never grants permission. Once authorized, reuse a matching `quote_ref` as `params: {"ref":"<quote_ref>"}` when available. Keep prompt-only tasks local. If generation tools are unavailable, give the prepared materials and identify the missing step.

基于 Higgsfield Talents Hub 的地点工具与 Joey 的 Scenecraft、Seedplate。用户指定的语言、项目风格、模型和画幅优先。未指定时沿用项目的交付方式。用脚本时内部规格为英文，最终提示词按用户要求输出。视频提示词沿用项目的中文流程。

## 开始前先决定空间与美术

**默认读 [实景美术与光线](references/art-direction.md) 并执行其中的七项判断。** 使用同一份地点记录。地图确定位置、通道与物件数，摄影决定此角度能看见什么、落在哪里、光照和材质如何响应。明确的用户要求、已批准的参考与手绘风格优先。已有卡片只在要求改动时编辑。新建写实主卡把判断写进 art 与原有 view、landmarks、light 等字段。不能只选择模板或仅添加几处磨损。拍摄角度用实景物体说清，不把构图分析词和故事动机写给图像模型。

## 场景设计 · Scenecraft v2 与 CineDance

每次新设计都先看 [Scenecraft 构图与细节](references/scenecraft.md) 的构图、可见度和光线部分，再按下表选一个交付类型。独立摄影稿按参考中的五段或六段组织，主卡走下面的七段结构。场景只保留一套空间依据。已经批准的场景卡、平面图、角色站位与主光不因风格建议被替换。不得为补足模板擅自增加剧情、角色或关键道具。

| 请求 | 如何处理 |
|---|---|
| A · 空间主卡，默认 | 先确定最能读出空间的视角、前中后景、视觉落点和负空间。把实景细节写进下方规格，在原生 card_build.py 的七段结构内完成。保持原有门窗、通道、尺度、光源和可用机位。 |
| B · 人物入景 | 以已定空卡与角色图建立独立构图稿，写明脚底接触、相对高度、遮挡层次与入射光。只用角色的长相和服装。人物稿与空卡分开保存，不把人物写入空景校验器或 place.card。 |
| C · 多角度覆盖 | 先定最宽主卡，其他角度都以同一张主卡为参考。按平面图说明相对站位、朝向、画面可见及被遮挡的地标。维持世界坐标和光源方位，180° 反打时左右会变，门窗与道具不能镜像搬家。新视角不重设坐标原点。 |
| D · 局部编辑 | 指明目标及原位置、改变后的具体外观和必须保持的部分。沿用底图，一次只改一个变量。时段、天气变化做同地点新状态，保持原机位与几何。只有真实布局变化才更新相应平面图。 |

### 如何让场景有人生活过

1. 先想清谁使用这里、会经过哪条路线、经常触碰哪些表面。把能看到的结果写入规格。用 `left/centre/right` 和 `floor` 指定物体、方位、材质和尺度，`focus` 指定眼睛先看哪里，`clear` 与 `clear_m` 留出走位空间。在干净、崭新、无人抵达或用户指定极简的地点，允许完全不加磨损。
2. 只选有依据的痕迹。新设计写进 art.details 并逐项检查距离、运动与受光。旧 traces 字段保留兼容。优先使用已有物件真实的受力、摩擦、水痕或修补。例如厨房的桌边沿两把椅子之间磨白，水槽下方一块旧漆鼓起。先按距离、运动与照度筛掉镜头读不到的细节，避免均匀撒脏、符号堆砌和挡住出口。后续反打只复现可见痕迹。
3. 主光的物理来源、质地、温度、落点、衰减和暗区写进 `light`，每种强调色对应一处材料或发光物。把空气的层次写进 `air`。默认用远近反差、湿反光、局部散射和轮廓区分景深。只有剧情或天气要求时才加雾，不用雾掩盖空间。明确要求的光影与画风优先。
4. 底图生成后核对出入口、人物活动净空、道具数量和摆放、主光阴影、表面痕迹与原案。通过后再确定 `place.plan` 和标签。不要把主卡当成首尾帧。已有卡片不重命名；新状态用独立真实标签。

### 外观与例外

- 用户明确要粗颗粒、失焦、旧 16mm 抓拍时，再读 [Seedplate 模板](references/seedplate.md)。确定一个主光、一个不挡调度的近端遮挡、一处视觉落点和有归属的物件。粗颗粒、偏焦、倾斜、暗角只进入风格稿。主卡保持可量读。只要单张氛围图时直接交付这一张，不额外提交底图生成。
- 独立摄影参考、人物图与新角度使用 Scenecraft 的摄影段落，明确与主卡的关系。动画、手绘、非写实场景继承项目风格并手写，保留相同空间约束。以上补充图不走只接受写实空卡的校验。主卡交由下方原生流程，别把两套固定段落拼接起来。
- 分镜与视频接入时，空间、材质和主光取自主卡，造型取自角色资产，风格稿只带入明确指定的质感。不要照搬角色三栏、灰底、选角棚光、辅助角度的构图或画面内的临时人物。已给指令和批准的资产优先。

## Inside CineDance

- A card is made per place, hour and state before any clip of that place (`cinedance-direct` asks for it in D1; `cinedance-scene` lists it as an `ASSET:`). Use the project's approved look: a stylised project takes its `style` here (neon noir, pastel, sci-fi, mythic); a natural one stays `natural`.
- The card owns the light: the scene engine never rewrites it. Another hour or weather is another card made by edit.
- Write the place's plan (`references/plan.md`) when the card is approved: `cinedance-scene` reads `place.plan` to compute set-ups, sides and whose face each shot sees.
- 同一场地和时段的备选构图按[候选与选定](../cinedance-scene/references/project-assets.md#候选与选定)保存。平面草图用 `layout`，正式卡用 `final`，已有候选确认后只选定一次。时段变化保留独立场景卡。
- Keep existing handles. For an approved card supplied directly, follow [project assets](../cinedance-scene/references/project-assets.md#一次登记) and run `asset_registry.py register` for `places.<place>` or its time card. Reuse `card` and the verified project library. Ordinary attachments need no Element.
- A drawn, painted or animated project: this script's fixed sentences are photographic (a still photograph on 35mm film), so its card is written by hand in the project's style anchor with the same content (the view form for the kind of place, every way in and out, the landmarks, one visible source of light, the place empty), or the user's own picture is registered as the card. The plan (`references/plan.md`) is written here either way.
- Use one optical treatment. For a later Anamorphic Lab pass set art.lens to neutral. Keep the plate’s approved look and physical light across cuts.

## 写实主卡构建

1. 用 [地图与美术字段](references/spec.md) 和 [地点样例](references/specs.json) 整理一份 JSON。每个新场景以地点、视角、地标、可见材质、实际主光、空气和调色为基础，补齐 art。选摄影类型，区分夜外开阔空间和城市实景灯，避免用一种灰雾或所有物体同样哑光来统一画面。
2. `python3 -IB scripts/card_build.py spec.json --out cards/ --plan` 输出七段并检查。依次为地点、视角、地图与可读细节、主光与空气、材质与颜色、摄影、空间保护。通道会同时输出平面图草案。其他类别依照 [平面图](references/plan.md) 填写。脚本仅在本地撰写。SPEC 或 FAIL 要先纠正。查看 warn、advice 与被省略项，按用户意图处理。除非明示复刻旧图，不要使用 legacy。
3. 主卡宽视角只负责解释空间。独立风格稿、人物入景、覆盖和编辑不受主卡空景检查限制。已批准的写实场景可以用 `python3 -IB scripts/coverage.py place.json view.json` 构建 B 或 C。反打按物理光源重算方位，别机械对调左右。
4. 用户只要提示词时到此为止。需要出图先核对权限和报价。实际结果要检查物体位置和可见性再登记，脚本通过不能代替成图审核。

## View forms (the script picks them from the kind)
- **room**: the corner form. "taken from one corner of the room diagonally across into the opposite corner"; the far corner on the left third; `left` = the short wall's one or two plain things; `centre` = the long wall's things from the corner ("a table by the corner, then the sink"); `right` = the largest thing at the right edge. Walls are named by what they hold (`short_wall`, `long_wall`); "back wall" draws a wall facing the camera. "Both walls run away from the corner at an angle" closes it. Respect the requested number of draws.
- **hall**: the same corner form, looking diagonally across the hall into its far corner. `view.long_side: "left"` mirrors a room or hall: the far corner on the right third, the long wall on the left (`left` = its largest thing at the left edge, `right` = the short wall's things).
- **passage** (corridor, keel catwalk, carriage aisle, ship passage): one-point down its length, the viewpoint close to one side; the far end small on the left third (`view.third`), `side` the near side running out past the right edge, `other` the side running away steeply; no off-axis angle. Inside a hull, ship, aircraft or train the card closes it all round (`closed`: the openings, or `false`).
- **exterior**: a building's near corner on the right third; its front runs away left, foreshortened.
- **street**: the far end on the left third; the near row (`side`) runs toward the viewpoint and out past the right edge, growing larger as it comes nearer. Only a street, or an exterior that names a shop, gets the shopfront and street-name sentences.
- **nature**: the line (shore, path, river) enters at a bottom corner and runs to the far third; the near ground blurs.
- **vehicle**: from outside through its wide-open door, diagonally across the cabin; "every seat is empty, the driver's seat included". A long cabin (bus, tram, carriage, van) still comes back down the aisle in about half the draws: prefer a three-quarter one.
- **other_world**: Another world only: "a real, untouched {place} on another planet, photographed on location for a feature film" plus the location-photograph sentence; `built: true` drops "untouched". An invented earthly place (a fantasy village) is a real place of its region and era.

## 风格

单色、黑白加一色和有意偏色保留用户的色数。颜色要附在表面或发光物上。主卡默认整体反差克制，暗部有层次、局部微反差清楚。只在光和距离允许的区域保留纹理。金属和釉面允许有局部镜面反射。边缘光、光晕和颗粒按任务选择，不要让所有材质共享一种反射。

## Composition
- The card camera stands where nobody in the story stands or sits: the video spec keeps `card_cam` off every spot (`references/plan.md`).
- Name every door, route and landmark the scenes use, the clear floor (`clear`, `clear_m`), and familiar-size things for scale (a 2-metre door). Draw exactly the props and counts the story needs.

## 光线和摄影

现场光源决定方向、光质、照程与明暗界限。反光和辅助实景灯不能抢主光，记录来源及影响的表面。跟随已批准的光质，不能因为切换连戏或出现近景而改回软光。夜景保持暗部可辨但不铺满蓝光。主光来自画外时也要明确物理来源。镜头光学只在艺术层设置一次。

## 提交与验收

- 优先采用用户或项目的模型与画幅。缺省写实主卡可用 Seedream，独立摄影稿可用 Nano Banana Pro。使用当前可用能力，估算费用并按授权张数生成。超时先核对任务，不盲目重发。
- 核对透视、遮挡、出口、净空和物件数量。空卡没有人物和意外倒影。检查明暗交界、亮部层次、局部反射、暗部颗粒、距离衰减、文字与画面边缘。人物稿检查着地、尺度、重心和受光。发现错误按对应维度返修，保持其他已定内容。
- 现有 example_*.txt 展示旧版空间模板，沿用时只借地理关系。默认成稿以新版构建为准。

## Second state by edit
Attach the base card as image reference on Seedream; send only the built edit (`card_build.py` on an edit spec):
`Keep everything exactly: the geometry, the viewpoint, the width of the view, the light, the materials and every thing in its place. Change only {one thing}: {what changes}.`
- One change per edit (the hour and the weather are two edits, the second on the first one's card); `card_lint.py --edit` OK (warns past 120 words); no new source (a lamp, lightning, daylight) unless `new_light: true`; "Change only the hour" keeps "the direction of the light" and may bring the new hour's source. `references/state_edits.txt`.
- A crowd version is the only card with people: adults at their own business (`crowd: true`), none near the viewpoint, none looking toward it.
- Start a completely new place from text. An approved location reference anchors derived angles, state edits and style variations.

## The video plan
For `cinedance-scene`: `place.plan` is a top view in metres read from the card (`x` to the right of its view, `y` away from its camera); fields, `ceiling_m`, props on the card and the card's video use (image reference only, never a frame): `references/plan.md`, `references/plan_example.json`. A passage: `card_build.py spec.json --out cards/ --plan` writes `<id>.plan.json` with set-ups from both ends and a side, all on one side of the action line (`blocking.line_side`).
- Every spot stands at least 1 m from the card camera.
- People face across or toward the card's view; one facing away shows a face only from in front: draw 2 m or more of clear floor there, or seat them across the view.
