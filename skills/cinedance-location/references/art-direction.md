# 一套空间，两组决定

Joey Scenecraft 负责取景、材料、可见度和摄影。CineDance 负责物理尺度、动线、锚点、轴线、光源的实际方位。两组决定共用一个地点状态。主卡只输出一份提示词。项目已有主卡时按实际图像继续，不为套用此流程重画。

## 先读空间，再判断画面

1. 按来源分工。底图控制布局、物体数量和状态。情绪参考只借色调、反差与光质。角色图控制身份和衣服。道具图控制形状与尺度。记录未知的背面，不能把推测写成已确认的门窗。
2. 在平面图标注出入口、活动净宽、机位朝向、人物位置、光源方位、主要物件与尺度。路线冲突时先调取景位置和遮挡，不擅自移墙或删道具。同一空间的状态变化和几何变化分开记录。
3. 一句话确定第一眼看到什么，第二眼看到什么。按机位高度、观看方向、前景遮挡、主体落点、运动留白与远处消失线安排。近、中、远各指一个实际表面。看不清的部分不补文字细节，需揭示的背面先做覆盖角度。平面图里的数值不写进独立摄影稿。
4. 从使用者反推物的状态。找动作反复发生的位置、接触方向、材料对接触的反应以及光线能否照到它。厨房水池下缘一条干燥水痕比满屋污渍有效。干净场所一样可用拉手与柜门的不同反射宽度表达区别。没有证据允许零痕迹。空间美术不增加故事线。
5. 先描述光落在什么表面、哪里停止，再写色彩。每个强调色要落回物件或有效光源。抛光钢、釉面、绒布可同框。明暗范围柔和，暗部有层次，焦内纹理清楚，亮部渐退。把微反差留在近处、清晰、光能照到的地方。不要给每个面统一套哑光、反光或锐化。空气从前景开始，越远反差越小，颜色向环境收敛。雾和烟只在具体天气或剧情需要时使用。
6. 对所有微小细节逐个判断距离、运动模糊、受光。任何一项不成立就退为轮廓或色块，或完全省略。明亮近景的杯沿能看见细釉裂纹，暗处远景只看见一段弧形反光。不能为保留纹理擅自把镜头推近。先把决定体现在所有字段，再用 details 过滤额外信息。
7. 最后检查主体是否从背景分离，主光是否解释局部颜色，反打是否看得到同一痕迹，进出路线是否能用。按镜头任务选用下面的摄影方式。已定项目风格优先，手绘用线条密度、色阶、重叠和留白表达同样深度，不强行加入胶片或写实材质。

## 默认摄影与例外

| 画面任务 | 视觉选择 |
|---|---|
| 叙事 narrative | 人眼或动作给出的高度，有意义的遮挡，克制的边缘衰减。注意前景不要挡掉手部和进出点。 |
| 陈列 editorial | 轮廓清楚，稳定机位，默认球面。空间关系确实对称时可居中。 |
| 动作 action | 先证明跑动路线和两端有净空。覆盖角度可低机位、广角、动势留白，模糊只给运动物。 |
| 演出 performance | 从观众边缘或台下建立前后层，轮廓光必须能找到物理来源，灯色只影响照到的区域。 |
| 空旷 empty | 静止，延长可读的空间梯度。允许主体是光照区域，避免把远处细节写得与近处一样清晰。 |
| 开阔夜外 open | 只有真实存在的发光物和它们的有效照程。远处天际亮度不照亮近景。保留剪影边缘，避免整场提亮。 |
| 城市或室内夜 practical | 按灯的实际位置划分局部亮区和暗区。冷暖交接要有来源，窗外的灯不能把室内均匀染色。 |

夜景叠加在画面任务之上。默认夜景由时间和地点类型选出。明确的月光、逆光、强反差、单色项目遵循用户与批准参考。主卡机位以空间能读清为先。故意偏焦、强倾斜、边缘大面积遮挡用 Seedplate 独立风格稿。已有椭圆散景的卡片不再叠加第二次变形处理。需要后续镜头实验室或 Log 转换时，用 neutral 和 clean 保持干净，专门流程只应用一次。

## 接入脚本

新写实主卡默认在地图规格中一起准备 art。以下示例配合 specs.json 的 back_kitchen_dawn。保持同一份 light、view、landmarks。intent 只能是能看见的视线落点。该层不接受第二份坐标、道具数量、主光方位或剧情。一个颜色对应一个载体，一种材料对应一个实际受光反应。

~~~json
{
  "register":"narrative",
  "lens":"anamorphic",
  "grain":"fine",
  "intent":"The blue lunchbox catches the eye first, the dark doorway second",
  "planes":["the edge of the cooker","the lunchbox on the table","the door to the yard"],
  "materials":[
    {"surface":"the polished steel of the kettle","response":"catches a narrow white strip along its lip"},
    {"surface":"the worn red laminate","response":"spreads the same window into a broad dull reflection"}
  ],
  "accents":[{"colour":"the muted blue","source":"the open lunchbox on the table"}],
  "details":[
    {"text":"a pale arc follows the table edge beside the chair","distance_ok":true,"motion_ok":true,"light_ok":true},
    {"text":"a hairline scratch on the dark far door","distance_ok":false,"motion_ok":true,"light_ok":false,"fallback":"the dark door reads as a single rectangle"}
  ]
}
~~~

只放新增可见细节，避免与 traces 重复。材料反应必须从底图或光线推得。程序按填写的三个布尔判断筛选，另有有限的明显矛盾检查，不能自动测量镜头分辨率或代替看图。主场景图不可在材质段重新安排灯位。新规格总是写实际的光质、方向、温度、照射面和暗区。艺术化场景若需取消写实结构，沿用地图后手写。

## 已定主卡的覆盖和人物入景

用 python3 -IB scripts/coverage.py place.json view.json，前者为带 plan、setups、light.key 的已核准地点对象，下例使用 plan_example.json。第一张附主卡。若有演员，后面按 people 顺序各附一张定妆图，不把人像棚光带入空间。无人物则省略 people。只写实景覆盖视图，正片另用分镜设定。

~~~json
{
  "approved_master":true, "setup":"B",
  "frame":"A medium view across the kitchen from just below eye level",
  "marks":["sink","cooker"],
  "occlusion":"A thin edge of the door frames the near side",
  "people":[
    {"spot":"table_sink_side","handle":"the short-haired woman in the dark apron",
     "action":"Her thumb pauses against the apron seam, her gaze resting on the table",
     "contact":"Her weight rests on one foot on the lino beside the table",
     "light_response":"The window catches the upper sleeve nearest the sink"}
  ]
}
~~~

程序用世界光源方位和机位朝向计算相对方向，按机位投影地标中心。遮挡、视场边缘、人物转脸受光要对照主卡、平面图和预演复核。光源出画依然有效。人物表情只写可分辨的部分，近景才讨论眼神与肤质。新角度必须看回原主卡，不串联上一个衍生图。首尾帧仅按用户明确要求另做。对局部编辑只写目标、变化、保留项。改变时间或天气另建状态，不能用新角度偷偷改变光源。
