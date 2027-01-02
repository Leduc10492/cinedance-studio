# 项目资产

在同一项目里，Quick、完整模式和资产制作共用这两份文件。脚本只处理本地文件，不登录平台，也不生成、上传或创建主体。

| 记录 | 唯一职责 |
|---|---|
| `bible.json` | 人物、造型、场地、物件和已定画风。用 `sheet` 或 `card` 指向稳定的项目标签 |
| `assets.json` | 按标签记录文件、指纹、版本、状态、平台绑定和历史。`_project` 存项目标识 |
| `00-project.md` | 保留导演笔记和镜次。脚本只替换带标记的摘要，旧手填表仅供追溯 |

## 继续项目

下文 `R` 指同包 `skills/cinedance-scene/scripts/asset_registry.py`，`P` 指有 `bible.json` 的项目根目录。每次只查当前人物、物件和地点。按名称查到多项时用状态或明确的路径消歧。核对候选图的实际内容，不能仅凭文件名选图。

```sh
python3 -IB "$R" show "$P" 外卖小哥 yard_grey
python3 -IB "$R" show "$P" @rider_winter
```

- 把草稿放在项目内。Quick 只需给 `cast:["@rider"]`、`costume:{"@rider":"winter"}`、`place:"yard_grey"` 和本场实际使用的 `props` / `beats[].thing` 等。按原规则写全创作与表演字段。已登记的 `people`、`things`、场地卡、`elements` 和统一画风由引擎按需补齐，状态用 `state`，场地时段用 `hour`。新写的相机、光线和动作仍归各镜。Quick 输出的 `spec.json` 可独立检查，改稿优先改原输入。
- 完整场景直接沿用项目 Bible 与原表演文件。Compiler 的 `pass` 保留用户成稿原文，先用 `show` 核实稿里的真实标签。直接附件沿用原顺序。新会话通过项目目录恢复，禁止从另一个项目、最近打开的网页或缓存路径猜 ID。
- `*.settings.json` 和 Quick 的 `receipt.json` 固定本次引用快照。`references` 决定顺序。交付时看正文、`.refs.txt` 和快照。缺图的完整模式可出文字稿，`unbound` 仍需补齐。Quick 选中未获批准的图片会停止。预留角色、待选图、普通附件和已核实的主体分开处理。`conflict` 表示平台信息待核对，本地稿仍可用原已选图，禁止沿用冲突的线上绑定。
- 每次批准、回读后只执行一次相应命令。版本变化时从原输入重建受影响的片段，再交付。旧构建按各自快照追溯，`.final.*` 始终指最近一次交付，`--allow-stale` 不能绕过资产校验。不要在提示词里写版本、路径、审批状态或 QA 信息。

## 建立项目或迁移旧项目

明确需要持久项目时才在项目根目录初始化一次。单次文本任务无需创建目录。旧项目先核对现有 `assets.json` 和参考图。只有已核对的旧式 `elements.json` 数组才加 `--import-elements`，它只读一次，不参与后续更新。旧主体 ID 需重新按项目核实。无 `_project` 的独立旧构建继续沿用原路径。

```sh
python3 -IB "$R" init "$P"
python3 -IB "$R" bind "$P" --higgsfield-root-id "$ROOT_ID" --libtv-project-id "$CANVAS_PROJECT_ID"
```

只绑定已核实的平台，可分次补齐，禁止悄悄换项目。测试副本初次初始化加 `--offline`，关闭生成请求和主体创建参数。同步到其他设备时一起带上两个 JSON 与引用的相对路径素材。保护项目 ID，勿打包进插件。

## 一次登记

先把角色、地点或物件的创作记录写进 Bible。选角只确定演员。用户选定正式图后，调用 `python3 -IB "$R" register "$P" change.json`。下面的例子给已有冬装记录接上第一张图。可一次提供由多条记录组成的数组。

```json
{"owner":"people.@rider.costumes.winter","display_name":"外卖小哥·冬装","source":"选片/冬装.png","status":"approved"}
```

`owner` 可用 `people.@id`、`people.@id.states.wet`、`places.yard`、`places.yard.cards.night` 或 `things.letter`。脚本沿用现有 `sheet` / `card`，没有时按角色与状态提出稳定标签，已知的真实句柄优先用 `tag` 明确指定。角色图也可同时承担该图已包含的道具，沿用它的 `sheet`，只附一张。`source` 复制到规范路径，`file` 登记已有项目相对路径并保留原名。另可登记已确认的 `media` 与 `kind`，或 `source_id` 与 `source_type`。普通候选用 `pending`，不覆盖正式记录。

| 类别 | 项目标签 | 新文件示例 |
|---|---|---|
| character | `@rider_winter` | `refs/char_rider_winter_image_v2.png` |
| environment | `@yard_grey` | `refs/loc_yard_grey_v1.png` |
| prop | `@letter` | `refs/prop_letter_v1.png` |

新造型开独立标签。修订同一造型时只给稳定标签、已读的旧版本、新图和明确的选定状态。`v1` 自动升到 `v2`，历史保留旧图和平台 ID。相同图片直接复用，禁止用覆盖旧文件的方式升级。新图须重新核实平台绑定。

```json
{"tag":"@rider_winter","expected_version":"v1","source":"选片/冬装修订.png","status":"approved"}
```

## 候选与选定

需要留多张图、跨会话选片或追溯制作输入时使用。直接收到正式图仍可走上面的单次登记。只存在一份候选列表 `assets.json → @标签 → candidates[]`。不分配新版本，不生成临时主体，不改原 `sheet` 或 `card`。同一标签下按加入顺序给出稳定的 `c01`、`c02` 等，选片时同时指明项目、标签和编号。默认查询只带数量，审阅时才取详细列表。

```json
[
  {"owner":"things.letter","source":"选片/甲.png","note":"右下角折痕清楚"},
  {"owner":"things.letter","source":"选片/乙.png","note":"封口压纹更接近原图"}
]
```

```sh
python3 -IB "$R" register "$P" options.json
python3 -IB "$R" show "$P" things.letter --candidates
python3 -IB "$R" select "$P" @letter c02 --approve
python3 -IB "$R" show "$P" @letter --history
```

- `register` 缺省为 `pending`。同批可加同一标签的多张图。`source` 收进项目的 `refs/candidates/`，`file` 就地登记。图片须能在项目内定位，或给出已核实且能区分各张图的真实媒体来源。用同一来源重放同一批不会增加编号。选图前核对实际画面、阶段与 `base_version`，不能按文件名、排序或最新时间代选。
- `stage` 默认 `final`，只有用户已确认该张正式图才执行 `select … --approve`。它按原登记规则写文件、关联和历史，不再重复 `register`。明确淘汰才运行 `reject "$P" @letter c01`。其他候选和旧版仍可查看。原图被替换、依赖已改选、正式版或拆分依据已变时停止，基于当前版重新核对。查询中旧轮次的待选图带 `outdated: true`。旧版候选要重新使用时先重新登记为当前轮候选。
- 中间图用 `casting / layout / sculpt / face / material / scale / detail`。例如 `{"owner":"people.@keeper","stage":"material","slot":"felt","source":"选片/毡.png"}`。同阶段同 `slot` 只选一个输入，多种材质各用一个稳定槽名。运行 `select "$P" @keeper c03` 仅标记 `selected`，不带 `--approve`。成图可用 `"inputs":["c01","c02","c03"]` 按实际顺序追溯同标签的所选来源。输入图、未选图和旧版本均不进入附件、平台参数和镜头快照。
- 1.8.0 原有的单个 `candidate` 或尚无正式版的 `pending` 可直接查为 `c01`，不批量迁移。旧候选缺失角色或物件路径时，核对 Bible 后在首次选定时加 `--owner things.letter`。直接用 `tag` 更新整张共用图时保留原关联。

## 拆出单件

角色图、场景卡和组合道具图可以共用。例如 `things.key.sheet` 和 `people.@keeper.sheet` 都为 `@keeper`。共用图已够用就直接引用。若只给钥匙补一张特写主图，按[道具制作](prop-design.md)检查外观后登记下例，指定新标签与原共用标签。核准后仅钥匙改指 `@key`，不会覆盖角色图。要替换整张共用图则直接按原 `tag` 办理，省去单件 `owner`。项目会核对拆分时的原图版本。1.8.1 新构建按本场道具检查图片关联，仍保留创作记录、剧本和表演的完整校验。旧构建若只留有整份 Bible 的指纹，第一次改关联后仍按旧规则核验。

```json
{"owner":"things.key","tag":"@key","expected_sheet":"@keeper","source":"选片/钥匙.png"}
```

## 平台绑定

仅用户授权操作平台时使用对应平台工具，依当前接口核对项目、素材、节点、引用格式和结果。下列 JSON 是传给本地 `sync` 的回读摘录，示例占位符须替换为该次实际结果。保留请求范围和实际数据，禁止手填成功。`python3 -IB "$R" sync "$P" reply.json` 只更新本地记录。有差异会保存 `conflict` 并返回 3，不会自动换造型。

**Higgsfield** 用 `elements_search` 的 `operation=projects` 核对项目根 ID。同名项目比对 ID。查询、创建、读取、修改都必须带 `scope.kind=project` 和同一 `project_root_id`。在项目 Elements 根目录创建，省略 `element_folder`。普通素材文件夹 ID 无效。失败或结果不确定先按项目查证，禁止回退个人全局库或盲目重建。

1. 已上传的本地选片可登记 `{"platform":"upload","tag":"@rider_winter","version":"v2","sha256":"真实文件摘要","media":"已确认媒体ID","kind":"image"}`。只有普通附件需求时到此即可。
2. 需要主体时，用项目完整列表和真实请求范围组成 `{"scope":{"kind":"project","project_root_id":"项目根ID"},"items":[],"has_more":false}`，分页查全后才可标记完成。执行 `python3 -IB "$R" hf-plan "$P" @rider_winter library.json`。已有匹配会给出 `elements_get`。需要新建才给出 `elements_create` 参数。名称、显示名、类别、版本分字段。仅用户指定真实句柄时给 `--handle`，其他情况省略 `name`，由平台派生。
3. 创建后按同一项目回读，提取实际 Element，使用 `{"scope":{"kind":"project","project_root_id":"项目根ID"},"items":[{"id":"主体ID","name":"rider_winter","category":"character","version":"v2","status":"completed","medias":[{"id":"主图ID","type":"media_input"}]}]}`。平台派生的句柄不同，单条回读加 `sync "$P" reply.json --tag @rider_winter`，同源核对通过后保存实际句柄与主体 ID。组 `asset_id` 不能代替 `element.id`。旧表有漂移时先查明主图并取得选定结果。
4. `hf_request.py` 自动读取项目绑定，主体只写一次 ID，普通图片才占附件位。文件、范围、版本或交付不符时重核并重建。脚本只准备本地参数。

**LibTV** 从同一画布项目实际回读，按稳定标签和当前版本整理 `{"platform":"libtv","project_id":"画布项目ID","items":[{"tag":"@rider_winter","version":"v2","node_id":"节点ID","asset_id":"素材ID"}]}`。只写真实返回的字段。执行 `python3 -IB "$R" libtv-refs "$P" out/clip.final.settings.json` 获得按附件顺序排列的节点，再依据实际节点类型选择 `referenceImageNodes`、`referenceVideoNodes` 或 `referenceAudioNodes`。不要把 Higgsfield 的 ID 填进画布节点。
