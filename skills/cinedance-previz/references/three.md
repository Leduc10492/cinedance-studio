# 三维表演层与机位

## 入口和数据

- 场景构建继续管理人物、位置、走位、镜头主体与时长。脚本不执行场景提供的脚本，不要求网络、账号或浏览器驱动。独立的 .3d.html 内嵌场景数据，可离线打开。页面和导出文件可能包含剧本和备注。
- 长边默认 1280 像素，24 fps，按场景比例出片。自定尺寸 `--res WxH` 时 MP4 的宽高均取偶数。`--movie` 用临时本机回环服务和无头 Chrome 生成帧，FFmpeg 编成无声 H.264。导出 <id>.frames/s01-start.png、s01-mid.png、s01-end.png 等，及 <id>.cameras.json。镜头表中的 warnings 只检查三个取样时刻。保存旧版请指定新的 --out。
- **可选表演层**放在本场独立的 JSON 中，用 `--performance 路径` 明确载入。以下字段都可省略。示例中的名称、角色和秒数需换成本场的值。

```json
{
  "title": "第一场",
  "timing": "resolved",
  "cameras": {
    "1": {"height": 1.55, "mm": 50, "look": [0, 2, 1.48], "end": [0, 0.12, 1.55], "label": "缓推"}
  },
  "actors": {
    "@actor": {"curves": {"nod": [[0, 0], [1, 1], [1.4, 0]], "lookUp": [[1.6, 0], [2.4, 0.45]]}}
  },
  "boxes": [
    {"name":"parcel", "size":[0.18,0.09,0.11], "grey":0.63,
     "keys":[{"t":0,"center":[0,2,1.1]},{"t":2,"center":[0.35,2,1.2]}]}
  ]
}
```

## 约定

- 可填 clip 校验 id。默认 timing=resolved。仅在每个原稿 beat 对应一镜、顺序和总时长一致且希望保留分秒切点时使用 authored。此时动作表记录 timing 和 resolved_timing，后者是场景编译时码。预演选项不会改写提示词或对话时间。
- 场景坐标为米，X 向右、Y 向纵深、Z 向上。camera 键用镜号字符串。from 默认用构建的机位，height 改机高，look 指定目标，end / endLook / endMm 控制终点，mm 以长边 36 mm 换算，subject 用角色或道具名检查遮挡。没有专用设置时优先保留机位位置，按主体移动和景别估算取景，需要时放宽视角。检查实际构图。
- 普通灰模可叠加 stand、sit、nod、lookUp、leanBack、handsUp、handsOnTable、point、gestureR、cupR 等 0–1 权重曲线。所有 curves 用按秒递增的 [全片秒数, 值]，首尾外保持。旋转用弧度。推拉使用默认幅度，复杂运镜应给起终点。
- 精细侧身交互可给 actors 下某角色设置 side（朝画右为 1，朝左为 -1）、hand（L 或 R）、bob（短发造型开关）、coat（灰度 0–230）和至少两项 keys。每项为 {t,joints}，joints 必须有 head、neck、hip、shL、shR、elL、elR、haL、haR、knL、knR、ftL、ftR，依次代表头、颈、胯、双肩、双肘、双腕、双膝和双足。坐标相对角色脚底的初始侧身局部轴，X 沿画面，Z 向上，根节点随 blocking 走位。该造型的躯干和双足按首帧定形，移动行走优先使用普通灰模。精细角色可用 pitch、yaw、roll、eyes（睁眼）、mouth（张口）、open（张手）、reach（伸指）、depth（手部前后偏移，米）。接触的道具和手需同时给键，逐帧确认。
- 普通箱体用 center 或有时间键的 keys，size 为宽深高。运动物可指定 shape 为 envelope，旋转曲线为 yaw、pitch、roll。customSet=true 时用 boxes 和 rods 替换默认地面和标记，rod 设置 a、b、radius、tone。rain 是雨幕起始纵深。mapView 以 Three.js 俯视坐标 {center:[x,-y],half:半高} 设初始范围。
- 高级精确机位可设置 pose，使用审片器导出的 cam 对象，优先于简写。pose 与镜头表采用 Three.js 坐标 (X,Z,−Y)，p 是位置、t 是目标，fov 为垂直角度，roll 为角度。请勿将它们直接当作场景平面坐标。

## 调整与回写

1. 空格播放，左右切镜。1 / 2 调整起点或终点，F 从当前帧开始。拖动环绕，右键平移，滚轮推拉。点写入起点或终点确认。导出修改会下载 <id>.edits.json，机位表按钮另存完整参数。
2. 使用原命令加 `--edits <id>.edits.json --out 新预演目录` 复现，保留原 --performance。源规格、构建或表演层改变后要重新确认。首次载入或改动后看首中尾和交接帧。
3. 需要回写时再加 `--revision 新草案目录`，写入 spec.json 和 performance.json。要求本地 place、逐镜对应，复用机位时分配空闲机位。场景只支持离散焦段、机高与起点位置方向，精确变焦、目标、滚转和路径保存在表演层。既有表演、台词和运镜文字不会自动改写。核对文字和外部 acting / bible 相对路径后，在新目录执行 g40.py build，再用新的两份文件重建。涉及剧情和表演变化以导演确认版本为准。

## 来源

三维编辑器、相机与基础人偶改编自 vargHQ/skills 的 threejs-animatic，快照 4810922f26e289cba917f0a1e5c1bb1d8e21548e。参考 code-to-video-previz 的米制校验和 varg-previz 的自动取景思路，CineDance 独立实现转换、表演层与离线导出。随附 three 0.181.2。许可位于 scripts/three/VARG-LICENSE.txt 与 scripts/three/vendor/THREE-LICENSE.txt。
