# 从故事功能到可识别的人物

结合 Joey 的 Story Bible Builder、Castkit 与 Seedcast。每个新人物先用一小段记录完成下列判断。自己读剧本、已定画风、演员和衣物参考提取信息。只问会改变身份或故事的关键歧义。没有答案时将非关键项留在设计草案，区分已知、提案和未知。不要给已定人物补生平、诊断、伤痕或永久记号。用户只想看三联图时不附长表。

## 写实人物的顺序

没有已定演员时，按 [选角与接续](casting.md) 默认先给 Seedcast 选角，等用户选择具体候选图，再用同一人做 Castkit。新角色只说三视图也一样。明确要影棚布光时按 [蓝灰棚](studio-lighting.md) 输出单张全身照。已有待选图时保留选择步骤。手绘沿用原画风。

## 1. 叙事和身体

- 功能。写成「谁的选择因这个人而改变」。职业只能提供工作姿势与衣物证据。记录发生前后分别想维持什么，当前正在克制什么。新增角色若只有职业，先提一个造型方向，不补情节。
- 选择剧本中已经出现的一次具体行为。记下习惯的手、受力点、动作大小、速度，以及停下时手放在哪、重心落在哪、视线停多久。主角和对手相同场合的反应至少能在一个尺度上区分。静止是基线，演出变化需要事件触发。
- 分清长期身份、该套衣服与暂时状态。长期项是比例、骨相、发际与辨识点。衣物版是版型、叠穿、后片和使用痕迹。疲惫、潮湿、局部受光和当前姿态只属于当前镜头或已定状态。切换地点沿用长期项，换衣不重选演员。
- 先看无色远景，靠外轮廓、头身关系、肩胯宽度或躯干与腿的关系分辨。中景再看合体程度、肩线、领口、袖口、搭扣和后背。近景再看眼距、眼睑、颧骨、鼻梁或唇线。避免仅用漂亮、清冷、纤瘦或职业词。性格不能决定脸型，独特五官来自已知参考或明确的造型提案。
- 一个有辨识度的形状加一个可复核的位置。可以是眉尾在外眼角上方的弧度、发尾与下颌的关系。无需加痣。以角色自身左右描述，重新转身后复核。手绘按形状、线宽、色块和剪影表达。按原画精度保留识别点，远景不写看不见的毛孔和细饰。
- 一套衣服一个主意。由内向外说明材质、颜色、重量、松量、下摆、鞋和扣合结构。明确哪里接触、哪里悬空、受力方向与后片。相邻深色用织法、边线或反射宽度区分。使用痕迹只能落在真实接触面。没有依据时留空。对照场景中会接触的表面，不能要求每处都磨损。
- 反查。遮住脸，能否靠外形认出角色？换装后，哪项不变？从背面还能读到服装结构吗？换光后身份还成立吗？检查与剧本和参考图冲突的左右、痕迹和臆测。只有描述通过不等于成图通过。

## 2. 从同一份设定输出不同材料

新角色用下面的 design 对象，和 [三联图输入](sheet-spec.md) 放在同一份规格里。所有设计字段由你从已知材料整理，别让用户填写 JSON。没有故事或只转旧图时服从原图，使用兼容简表或手写，不能虚构压力和习惯。脚本仅做结构与部分措辞检查，不会看图或替你判断因果。

~~~json
{
  "function":"她在对方停顿时仍维持店里原来的节奏",
  "pressure":"等一句答复，表面继续做手上的事",
  "habit":"右手擦杯，左前臂常压在台沿",
  "rest":"动作停下，左腕仍贴着台沿",
  "proportion":"Her shoulders are slightly narrower than her hips",
  "feature":"Heavy upper eyelids above wide-set dark eyes",
  "marker":"The left brow tapers just above the outer corner of the left eye",
  "fit":"The apron hangs straight from the chest and gathers at the left hip",
  "back":"Two straps cross below the shoulder blades and tie on the left",
  "dark_layers":true,
  "separation":"The cotton absorbs light while the black twill binding holds a narrow satin edge",
  "wear":"The left cuff has a broad flattened patch",
  "gesture":"One thumb rests against the apron seam"
}
~~~

这是虚构角色设计示例。不能把示例细节移给用户已有角色。function、pressure、habit、rest 只交给导演和表演。proportion、feature、marker 会进入可见设定。黑色相邻时填 dark_layers 和 separation，wear 按依据选填。下面几种输出从同一个人物记录取值。

- mode 为 face 时填 body、skin、face、eyes、hair，可选 base_top。记录默认妆面与发型。设计对象只用前七个字段，face_ref 仅在已附同一人物的脸图时为真。锁脸用平视，3:4 设置在工具中。未获确认不能沿用为定妆依据。
- mode 为 castkit 时填简表和 design，identity 只写其余必要外形。fit 和 back 对应正背画面。脚本保留等重中立站姿。情境动作、失衡和主光不得写进母图。
- mode 为 studio 时，已有图优先。保留这一人的身份、身形、已定衣装和材料细节，单独写本次姿态，省去背视、表演推演与原图布光。
- mode 为 seedcast 时在同一份 design 加 gesture，配合 stance 写一项自然的小动作。只用于从文字创建的成年写实新演员。不要另附旧脸。把身形、眼鼻、背面与表演气质写成同一个人。如同时传入旧表的 markers 字段，以 design.marker 为准。
- 用 python3 -IB scripts/sheet_build.py sheet.json 只取画面文案。加 --handoff 只取身份、服装、表演笔记。多场项目存入已获准的项目记录，沿用现有标签。表演模块根据戏选择习惯或偏离习惯的时刻，不凭笔记增加事件。声音和对白沿用已定记录。三联图、主光与表演字段各归其位。
- 用户指定语言、正侧背等自定义格式、非人类或有意特殊体态时，按同样检查手写，不用自动体态词筛选强改设计。明确的生理不对称属于身份，正交朝向只消除姿态偏转。
