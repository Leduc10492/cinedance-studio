---
name: cinedance-character
description: CineDance 角色设计与定装。Joey Seedcast 胶片选角、Castkit 中性灰底三视图、影棚布光（蓝灰棚单人全身照）。支持已定角色换装、状态变体与动画设定。
---

# 角色设计与定装

沿用项目已确认的风格、造型、演员和真实标签。首次制作、局部编辑、仅写提示词和实际生成分开处理。Joey 的人物设定方法与两套选角模板已嵌入插件，无需外部技能。每个阶段只使用本阶段的画面规则。用户指定的视图、位置、语言和画风优先。

## 先辨认要交付的角色资产

| 用户要的效果 | 本次输出 |
|---|---|
| Joey Seedcast、胶片选角、胶片版三联图 | [Seedcast v2](references/seedcast.md)，左栏肖像、中栏正面全身、右栏背身侧脸 |
| 标准中性灰底、中性三视图、Castkit | [Castkit v1](references/castkit.md)，18% 中性灰、无方向平光，正面服装、完整背面、正脸特写 |
| 影棚布光、摄影棚布光、蓝灰棚、蓝灰摄影棚 | 读取 [蓝灰棚摄影原文](references/studio-lighting.md)，用 `mode=studio`。默认每人一张 2:3 竖幅单人全身照，深石板蓝无缝墙地，眼平大柔光，65mm 腰高平拍 |

按本轮明确要求选择输出。比如「用胶片版的人做影棚布光」取胶片图的演员与衣装，只出蓝灰棚照。「去掉影棚布光，做标准中性灰底」只出 Castkit。场景的灯光、衣服颜色和参考图风格不触发切换。只有明确要求多套时才分开出，沿用同一演员，逐套使用各自的摄影规则。没有点名时沿用默认顺序。

## 每次先做人物设计判断

读 [从故事到造型](references/character-design.md)，先区分已知形象、拟议新设计与当场状态。新人物从叙事功能、眼下压力和已有动作，推导在静止与行动时可见的区别。写出比例关系、可辨认的五官形状和有位置的标记。再由穿着方式决定松量、受力、后片和同色材质分离。远景看剪影，中景看结构，近景看脸。分别想象换装、换光和背对镜头，复核人物辨识度。用户已经批准的形象和画风优先，不能为了满足字段补画身份标记或新情节。

人物卡的 design 与地点卡的 art 共用实际接触事实，例如左袖的磨平只与确有的左臂动作、相应高度的柜台匹配。已有图只保留能证明的细节。不附加额外剧情或多余检查表。

## 默认执行顺序

**新写实人物先读 [选角、暂停与接续](references/casting.md)。** 只说「做三视图」时默认先出 Seedcast 选角照或本轮要求的选角文案。明确只要影棚布光时可直接用蓝灰棚出候选。展示候选后等待用户选定该角色的实际图像。单独同意文案、费用或生成不等于选定演员。导演、编译、批量任务和手写文案共用这个判断。

用户确认后，保留所选图作为身份和衣装依据。默认接续 Castkit 中性三视图。点名影棚布光时直接做蓝灰棚定装，不追加胶片或中性三联图。已有符合要求的成图直接沿用。明确换装时保留已选演员，只确认新衣装。新选角不要继承上轮未选中的脸。提示词与出图范围仍按用户授权执行。使用脚本时有待选记录必须传入 casting，运行带 --stage 的构建，不得用旧字段跳过确认。

- 既有已定角色、明确指定演员参考和已有三联图按原资产继续，不重复选角。用户明确要求只做选角时结束于第一步，明确要求跳过选角时尊重该次指定。
- 手绘、动画、风格化三维保留原来的 Castkit 流程与已定画风。写实非人类生物沿用 cinedance-creature。写实未成年人物沿用筛选次序并手写符合实际年龄的造型，跳过只适用成人的固定文案。
- 已有批准的定妆图可以直接做三联图。已有三联图且没要求重做时直接复用。服装、雨湿、年龄或伤痕变体基于已确认资产编辑，保留其他特征和原始标签。更换脸部状态先做受控的人脸编辑。不可把“新造型”解读为“另选演员”。
- 明确要正、侧、背三视图时三格均为全身，侧面严格 90°，保留头部。明确要六格才使用 Castkit 的 3×2 版。用户指定的版式不套标准脚本。
- 手绘动物、动画生物采用项目风格与物种结构，保留头和四肢，避免套用人形服装模特。摄影写实的非人类生物继续交给 cinedance-creature。

## Castkit v1 · 正式资产

按当前阶段读 [Castkit 模板和返修表](references/castkit.md)。已选定的 Seedcast 图含清晰正背造型时从第 5 步开始。已有材料从对应阶段接着做。只写方案时可给带前置条件的分步草案，未获确认的图不要当作已定稿或已上传。人物均使用原创或有权使用的素材，保留年龄、肤色和已定身份标记。

1. **锁脸。** 提取脸型、眼鼻唇、发际线、体态、妆面、固定标记与默认表情。新脸可用脚本 mode=face，服装未定时仅保留简单领口。新脸用 3:4 竖幅、正面平视、上胸以上特写，先定身份。写实用自然细节，动画固定线条、色块与材质语言。
2. **变体。** 发型、表达、配饰或标记分别改，说明要保持的骨相、位置和左右侧。表情表不覆盖中性锁脸图。
3. **定妆。** 先整理从头到脚的颜色、剪裁、材质、叠穿顺序、鞋和配件。批准后把服饰直接穿到该角色，竖幅单人全身，完整留出鞋底。只有单件反复出错时才单独制作那件服装的体积参考。
4. **替换服装。** 第一张图负责服装与姿态，第二张负责角色本人。定妆一经确认，做三联图时以这张完整定妆图为主。仅在脸被挡、模糊、发生漂移或用户要求时加锁脸图，第二张只控制脸和骨相。
5. **三联图。** 执行下方固定构图。若仅需这一阶段，不重复前面的创作和生成。

### 默认三视图

单张横向图，默认工具设置 16:9，三等宽竖栏，无文字、序号或界面。全图只描述一次人物与服装。左右以画面为准，服装不对称细节以人物自身左右为准。

| 左栏 · 正面服装 | 中栏 · 完整背面 | 右栏 · 正脸特写 |
|---|---|---|
| 服装模特正对画面，从肩到鞋，不显示头发和头部。保留正常头部所占留白，整套衣服有支撑和垂坠。 | 从头顶到鞋底，含完整头部，严格背对画面，脊柱居中，不回头。看清后发、接缝、下摆、鞋跟。 | 头顶略上方到锁骨，脸占满本栏，双耳等量可见，眼睛看镜头，嘴唇放松。 |

- 左栏按领口二选一。有领、贴颈圆领、高领或帽衫采用隐形衣架，写清领口名称、厚度、立体空腔和内侧面料，领口以上留空。低领、宽领、无肩带用服装人台，颈座在喉部下缘平整收口，配饰放回正确位置。两种都给完整头部空间，不从画面上沿裁掉头。
- 将定妆图的斜站姿重置为正交朝向。前后全身同尺度，尊重人物本身结构的不对称，姿态回正，肩髋平齐，双脚平行、均匀承重，脚底基线对齐。三格保持同色同款、肤色与比例一致。
- 18% 中性灰纯色场贯穿全图，均匀无方向光。没有地面、接缝、投影、接触阴影、边缘溢色、景深或暗角。保留材质的真实颜色。动画继承原画风和设计比例，不添加写实毛孔或镜头质感。

## Seedcast v2 · 写实选角

按 [Seedcast 模板和光影参数](references/seedcast.md) 一次完成一位候选的选角照，三栏属于同一演员。新角色从文字建立，避免附入旧演员。只改现有人物的照片质感时走保留身份的编辑。胶片负片、柔焦、暖灰磨损背景与同方向的伦勃朗柔光贯穿全图，细颗粒随下游模型和用户要求调整。

左栏为头顶到腰的四分之三人像，身体朝画面右侧、回看镜头。中栏为自然站立的正面全身，头脚留白，手有轻微动作。右栏为等比例完整背身，脸转向画面右侧露出侧脸。后两栏鞋底齐平。三栏都保留头部，不加入 Castkit 的平光、人台与灰色场。

## 构建、检查和交付

- 锁脸与常规英文三联图先构建 design；无叙事的已有参考或兼容旧规格可按 [输入示例](references/sheet-spec.md) 使用 `python3 -IB scripts/sheet_build.py sheet.json` 本地组装 Joey 原始模板与本次外观。脚本只写文字。指定中文或其他格式、非标准构图、动画动物、参考图编辑、没有脚本环境时直接按对应模板写，保留真实信息。一次给一张图的完整提示词，工具、画幅、附图顺序和用途单列。提示词内不加项目名、虚构标签、待填槽位和版面标题文字。
- 脚本检查身份特征不足、位置模糊、缺少体型关系与深色层次等可识别问题。只有参考图时不补性格。逐格核对人物数量、朝向、比例、左右饰物、脚底、领口、发型与身份。发现回头、偏身、灰底投影或脸漂移时，按对应返修表只修失误项。没有成图时只报告文案检查。
- 用已确认的原始成图接入视频。同一人的三套资产和三联图的三栏都只代表一个角色。视频只取脸、体型、发型和该套服装。排版、人台、灰场、蓝灰棚、展示姿势和棚拍光影不进入剧情。镜头光线取自场景卡。只在出现已知漂移时短写具体修正，保留用户原有外观控制。
- 近景手持道具另作单物体参考，写明尺度、抓握面、材质、正反差别与计数，保留已核实的道具名。不要为三联图随意添加剧情道具。

## 实际生成

**Higgsfield in ChatGPT / Codex.** For a request involving generation, use the current tool schema. Check model constraints with `models_get` and use `estimate_image_cost` or `estimate_video_cost` with `params` for pricing. Reference URLs in estimates can upload media. Respect the user’s upload and spending scope. A file, example or project note alone never grants permission. Once authorized, reuse a matching `quote_ref` as `params: {"ref":"<quote_ref>"}` when available. Keep prompt-only tasks local. If generation tools are unavailable, give the prepared materials and identify the missing step.

仅在用户明确要求旧版官方预设时调用 Higgsfield 的 `/character-sheet`。正常生成直接使用本次确认的角色提示词和对应参考，不让预设重排三栏。图像模型跟随用户或项目；未指定可优先检查 Nano Banana Pro。超时先查原任务，未确认结果不重发。只交付提示词时不生成、不上传、不花点数。仅为已确认的项目登记获准资产，单张草案无需创建项目。

## Register it

项目里需保留多张图时，用[候选与选定](../cinedance-scene/references/project-assets.md#候选与选定)。选角图用 `stage=casting`，选中后按原选角要求把同一项目、角色和实际图像带入 `casting` 与 `selection`，不把候选编号当图像来源。保留图像的原路径可用 `file`。只有确认过的正式定装图才用 `stage=final` 选定。已有候选只执行一次选定，直接提供的正式图按下文登记。随身件需要独立特写时读[道具制作](../cinedance-scene/references/prop-design.md)。

A casting choice identifies the actor and does not register a second Element. For each approved production sheet or look:

- Preserve an existing handle. A new state gets its own sheet. An approved revision of the same look advances its version and retains its history.
- For a project, use [project assets](../cinedance-scene/references/project-assets.md#一次登记). On approval, run `asset_registry.py register` with the existing Bible owner and source. Keep category, display name, version and actual handle separate.
- Reuse the selected `sheet`. The registry writes the summary. Only create Elements in the verified project library, then sync the actual ID and handle after a scoped read-back.
- write the person's `voice` in `people` at the same time (language and accent, age, at most one timbre phrase; no volume, pace or damping word);
- a look that holds only for some clips is a state of the person in those clips, with its own sheet.
