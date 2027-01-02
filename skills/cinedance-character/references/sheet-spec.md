# 角色构建

新设计先读 [人物设计](character-design.md)，从完整的 design 开始。下方是旧版已定造型的兼容示例。简表也会筛掉空泛描述，缺少的事实从参考图和已定记录读取。

用真实定妆信息替换示例内容。把单个对象写入 UTF-8 文件，再运行 `python3 -IB scripts/sheet_build.py sheet.json`。路径相对于本技能。脚本按所选模式读取内置 Joey 模板或蓝灰棚摄影原文，只在本地输出英文提示词，不创建或上传图片。不要把不同路线的字段混在一起。脚本检查输入结构，图片是否获准及渲染结果由你另行核对。指定其他语言时按同一视图关系撰写。

## 影棚布光

指定「影棚布光」或「蓝灰棚」时选 `mode=studio`。单人、竖幅、从发顶到鞋底。见 [摄影原文、附图顺序与可运行示例](studio-lighting.md)。不要混入其他两套的背景与版式。

## 写实项目默认先选角

按 [分阶段输入](casting.md) 执行。项目新建写实角色用下方 Seedcast 输入和 casting 记录。用 --stage 只取当前阶段。等待选择期间没有下一阶段提示词。已有已批准的定妆参考和非写实项目才直接从下方 Castkit 简表开始。

## 已有定妆图的 Castkit 简表

依据已确认全身定妆图填写。身份和服装各写一次。只有实际附了第二张锁脸参考才设 face_ref 为 true。高领、衬衫领、圆领、帽衫用 collar，写出具体领口。开阔低领用 open 并省略 collar。项链可用 neck_accessory 写它在领口的落点。拖地长袍用 bottom 写可见下缘。手绘、动画、风格化三维把 medium 设为 drawn，并在 style 填入已确认风格原句。

~~~json
{
  "mode":"castkit","outfit_approved":true,"medium":"photo","face_ref":false,
  "identity":"Compact build, warm brown eyes, short black bob ending just below the jaw.",
  "outfit":"A cream ribbed sweater, a charcoal wool skirt, dark socks and black loafers.",
  "neckline":"collar","collar":"cream ribbed crew neck","bottom":"the black loafers",
  "rear":"The bob clears the collar. A single back pleat and the shoe heels remain clear.",
  "portrait_edge":"The cream ribbed collar enters the lower edge."
}
~~~

## Seedcast 兼容简表

适合全新成年角色。target 可写下游模型，Muse Video 2、HappyWan 或未指定时有细颗粒，grain 布尔值可以覆盖。自定义布局、非成人角色、已有演员定妆沿用正文的手写或编辑路径，保留原年龄与身份。

~~~json
{
  "mode":"seedcast","subject":"man","target":"Muse Video 2",
  "body":"A stocky older man with rounded shoulders broader than the hips.",
  "face":"Warm brown eyes and a bent nose with a high bridge.",
  "hair":"Close cropped silver hair.",
  "outfit":"A faded indigo cotton work coat, tan trousers and brown leather shoes.",
  "gaze":"Patient and amused.","stance":"One hand resting in a pocket, the other hanging loose.",
  "rear":"A single center seam and worn heels are visible.","markers":"nose bending left just below the bridge"
}
~~~
