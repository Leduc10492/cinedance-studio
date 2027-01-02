# 影棚布光 · 蓝灰棚全身定装

当用户给人物做「影棚布光」「摄影棚布光」「蓝灰棚」或「蓝灰摄影棚」时用这一套。它是独立的写实定装照。用户说「用胶片版做影棚布光」时，胶片图提供角色，蓝灰棚决定输出。提到棚光、服装是蓝灰色、要求去掉棚光、比较三种风格或给场景布光，都不自动选它。只要文案就交付文案。

## 交付一张照片

默认每个角色单独一张 2:3 竖幅。单人站立，从发顶到鞋底完整入镜，脚下有地面和自然接触影。背景为低饱和深石板蓝无缝墙地。相机退远，65mm，腰高，光轴水平。主光在眼睛高度，用正面巨幅柔光照匀全身，让眉弓下仍可看清双眼及眼神光。发梢用克制的冷色轮廓光。保留皮肤质感、织纹与服装本色。

## 附图与人物

1. 复用本次指定的人物或已确认的选角图。图一固定脸、年龄、发型、肤色和体型。先看实际画面。Seedcast 或同构胶片三联图取左栏脸、中栏身形与衣装。标准 Castkit 取右栏脸、左栏正面服装和中栏身形。单张定妆照直接取本人。只借形象，换掉原布景、色调、光型与分栏。
2. 选中后如已确认换装，下一张只负责新衣装。其余服装、鞋、配件或道具图按真实顺序补细节，不借用其中的人脸。没有附图时不写「参考图」或编造编号。实际工具需要引用标签时，严格对应真实附件。不能把原图的三栏生成为三个人。
3. 另写这一个人的可见特征、衣物、鞋、自然站姿和明确要求的道具。沿用已定外观和左右手。避免无根据的配件、身份标记与剧情动作。全新写实人物明确只要影棚效果时可按本轮外观设计出一张候选，等待选择。没有要求影棚布光时仍走 [原选角顺序](casting.md)。
4. 下方摄影原文只出现一次。普通成年写实全身照默认采用原文。已定体型与模板比例冲突时以本人为准。指定其他景别、构图、比例或未成年角色时手写适配版，保留蓝灰墙地与主辅光，去掉不适用的成人比例、镜位或全身限定。指定语言优先。模型、尺寸、数量、参考用途在工具参数或交付说明中单列。

## 可复制的摄影原文

~~~text
Make a natural, elegant live-action cast portrait on a smooth, muted deep slate-blue seamless floor and wall. Bright soft frontal daylight balanced from the crown down to the ankles. A very large source at eye level gives a glint in BOTH eyes, clean open shadows under the brows. Gentle cool outline on hair. Luminous true skin, crisp weave of real cloth, dimensional softness and filmic contrast. Exactly one performer, no panels, props on stands, typography or background objects. A level 65mm lens across the room at waist height. Show both entire shoes with floor below. Keep the figure tall in frame, about 90% frame height with convincing adult proportions, natural length of torso, long legs, approximately 7.5 heads high.
~~~

## 构建示例

从本技能目录运行 `python3 -IB scripts/sheet_build.py sheet.json --stage`。下例的图片标识是示例，使用时换成实际素材并删去未用的字段。脚本只组装文字，附图清单由宿主按顺序绑定。单张定妆图用 `actor_view: "single"`，标准中性三联图用 `"castkit"`。

~~~json
{
  "mode": "studio",
  "actor_image": "chosen-triptych.png",
  "actor_view": "seedcast",
  "wardrobe_refs": ["tailoring.png", "shoes.png"],
  "pose": "Relaxed shoulders, chin level, one foot half a step forward."
}
~~~

- 有选角记录时用原来的 `casting` 取代 `actor_image`，指定图的实际版式。已展示但未选定的候选仍返回 `await_selection`。换装待确认时返回 `await_outfit`。不传入旧的授权标志代替选择。
- 只有文字时省去图片字段，使用已定 `identity` 与 `outfit`，或沿用 Seedcast 描述中的 `body`、`face`、`hair`、`markers`、`outfit` 和适用的 `design`。只写本次指定的 `pose` 和 `props`。需要严格沿用已有比例时设 `preserve_proportions` 为 true。
- 输出只含这一套摄影。避免混入伦勃朗三角光、暖灰旧墙、18% 平光、人台、拼贴或任何标题。两套以上只有在用户明确要求时逐份生成，同一人始终使用同一身份依据。出图后核对脸、左右、脚底、衣物和双眼受光。经用户确认后按原规则登记，剧情镜头的光线仍由场景决定。
