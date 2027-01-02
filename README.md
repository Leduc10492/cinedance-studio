# CineDance Studio

## 1.8.2 · 原文锁定和逐镜光色

Quick 按分镜来源选择 Direct 或 Compiler，分别核对风格和整场叙述的逐字锁定。继承旧稿时，Style Prefix 保留跨镜影调和质感，场地交代光源初态，各镜写曝光、光色和材质，光变跟随动作。保留明确锁定的原文、控制串和纯空镜。修正跨句误判打斗、画外角色入画和部分叙述重复。回执与[批量检查](skills/cinedance-direct/references/quick.md#交付检查)可追溯字段使用、原文来源和逐镜光线。

## 1.8.1 · 道具和候选图

[道具制作](skills/cinedance-scene/references/prop-design.md)沿用场景引擎和 `things`。角色、地点、道具和 [Creature](skills/cinedance-creature/SKILL.md) 共用[候选与选定](skills/cinedance-scene/references/project-assets.md#候选与选定)。多张备选留在同一标签下。中间图仅用于制作，确认过的成图才进入镜头。原版单张登记、Quick 与完整模式继续可用。

## 1.8.0 · 项目资产

单 Agent 的 Quick、完整模式和角色场景制作共用[项目资产](skills/cinedance-scene/references/project-assets.md)。`bible.json` 保存角色与造型关系，`assets.json` 保存选片、各版文件和平台绑定。切换会话后从项目路径按需查找。已登记项目按真实附件固定版本，换图后只重建涉及该图的片段。Higgsfield 主体限定在已核实的项目库。LibTV 节点独立核对。所有脚本都在本地读写，不会自行发送平台请求。

## 1.7.3 · 单 Agent 原生 Quick

Direct 与 Compiler 共用[原生 Quick](skills/cinedance-direct/references/quick.md)。单个 Agent 写一份场景规格，Quick 核对原文和镜次，按镜调用表演与打斗模块。场景引擎 `g40.py` 解算一次，`writer.py` 的 v2 写出完整提示词。普通场景规格沿用原流程。

原文与创作分开保存。已有逐镜设计绑定 source，独立新镜可走 Direct。风格锁定与整场段锁定分别核对，`opening` 记录实际组合和跳过的字段。批量检查用 `audit.py` 加所选结果目录。详见[原文、创作与省略](skills/cinedance-direct/references/opening.md#原文创作与省略)和[交付检查](skills/cinedance-direct/references/quick.md#交付检查)。

新写的 Style Prefix 统一本场的影调、色彩关系和成像质感。`place.light` 给整场共用的光源，`beats[].light` 直接写进对应镜头。光变跟随 `do` 的动作时点。每镜的曝光、焦点、受光方向、反射与遮挡按实景关系独立设计。`delivery.style_source` 记录出处。继承旧稿时保留控制串，把旧版多栏目拆回对应字段。只有明确要求逐字保留且出处可核对时才填 `delivery.style_verbatim: true`。前缀锁定不改变逐镜检查。Quick 摘要的 `shot_lights` 和 `light_holds` 分别列出独立光线句及有依据的延续镜号。详见[开场与原文](skills/cinedance-direct/references/opening.md)。

```sh
python3 -IB skills/cinedance-direct/scripts/quick.py request.txt spec.json --out result
```

`result/spec.json` 是补齐开关的唯一原生规格。`result/prompt.txt` 和 `result/out/<id>.prompt.txt` 逐字节一致。`receipt.json` 可核查原文、分段指纹、镜次、对话段、专项和解算报告。改稿时从规格改，另选空目录构建。仅重放原生引擎可运行 `python3 -IB skills/cinedance-scene/scripts/g40.py build result/spec.json --fresh --out replay`，这条命令不校验用户原文。已有 Studio 分镜草稿用 `--replay`，1.7.2 的短草稿用 `--legacy`。

## 1.7.2 · 蓝灰棚全身定装

- [角色设计](skills/cinedance-character/SKILL.md) 有三种输出。Joey Seedcast 是胶片选角三联图，Castkit 是标准中性灰底三视图。[影棚布光](skills/cinedance-character/references/studio-lighting.md) 是 2:3 蓝灰棚单人全身照。
- 说「用选好的胶片版做影棚布光」即可沿用本人的脸、身形和衣服。只出指定格式，多套按需分别制作。未指定时，新写实角色仍默认先选角再做中性三视图。

## 1.7.0 · 人物设计、空间与摄影

- [人物设计](skills/cinedance-character/references/character-design.md) 吸收 Joey Story Bible Builder 的人物功能、当前压力、动作习惯与静止基线。身份、衣服和表演分别记录。锁脸、Castkit、Seedcast 共享同一人物设定。
- [实景美术](skills/cinedance-location/references/art-direction.md) 与空间图共用地点。主卡根据场景任务和光线表现材质，按距离、运动与亮度筛选细节。反打从同一套机位和光源方位计算。手绘与单色项目沿用已定画风。
- 新建写实主卡默认启用 Scenecraft。已批准的图和标签照旧。旧地图可以复用，只有要重建 1.6 的原文时才指定 finish 为 legacy。旧卡的柔哑光、强制高光溢出、统一深黑和圆形散景不用于新卡。摄影、材质判断不改变平面图。
- 脚本只做本地文本构建与预检。没有实际图像时不宣称成图通过。

## 1.6.0 · 角色三联图与实景设计

- [角色设计](skills/cinedance-character/SKILL.md) 默认用 Castkit v1。左栏展示正面服装，中栏展示完整背面，右栏展示正脸特写。指定胶片选角照时用 Seedcast v2，切换为四分之三肖像、正面全身、背身侧脸。明确指定正侧背时按指定视图排版。
- [场景设计](skills/cinedance-location/SKILL.md) 把 Scenecraft v2 的构图、生活痕迹和反打连续性写进场景卡流程。按需用 Seedplate v1 做粗颗粒氛围图。保留平面图、主光和原有角色标签。旧规格无需迁移。
- 资产方法和模板来自 [Joey](https://higgsfield.ai/@joeysnoisygroup/blogs/all-my-claude-skills-for-better-prompting) 公开提供的四个技能，已随插件内置。人物与场景提示词可单独交付，生成图片仍按项目授权执行。

## 1.5.0 · 按需三维预演

只写提示词时继续走 Direct / Compiler 快速模式。要求预演时，从同版场景构建直接生成离线三维审片器，无需先画手绘分镜。按 1 / 2 调整起止机位，保留修改文件，确认后可导出新规格草案。

```sh
python3 -IB skills/cinedance-scene/scripts/g40.py build clip.json
python3 -IB skills/cinedance-previz/scripts/previz_build.py clip.json --movie
```

打开 out/previz/ 下的 .3d.html 审片或查看 MP4。只要页面可省略 --movie。用 --performance 指定表演关键帧和精确机位，用 --plan-only 沿用二维走位图。详见 [三维预演](skills/cinedance-previz/SKILL.md) 和 [表演与回写](skills/cinedance-previz/references/three.md)。

## 使用入口

在 GPT 或 Gemini 单独选择 CineDance Studio 即可。先看谁设计镜头，再决定要执行哪些步骤。

| 你给出的材料 | 入口 | 默认交付 |
| --- | --- | --- |
| 想法、剧本、一个还没拆镜的场景 | Direct 导演模式 | 设计镜头与切点，给中文提示词 |
| 分镜一、分镜二、镜头表、既定动作 | Compiler 分镜细化 | 按原镜次细化构图、动作、说听反应和声音，给结构化提示词 |
| 已有稿件的局部调整 | Compiler 局部编辑 | 只改指定内容，其他段落原样保留 |

直接说「按我的四个分镜细化，保留每句对白和结尾」。Quick 按题材完成可复用的画面风格、整场叙述、真实参考、人物表演与空间物件、对白及声音、逐镜与连续性。无需给每个动作点名技能。发生肢体对抗且有对白时，同一镜会使用打斗和表演两项。提示词、构建建议与执行记录分开保存。

- **默认快速**。当前宿主编写，按镜处理专项，交付提示词。可运行 Python 时调用本地构建器。只有文本能力时在同一会话细化，注明未运行脚本。
- **指定完整模式**。Direct 按完整场景流程构建，Compiler 保留原设计，通过 pass 模式核验。预演、复审和生成按需执行。
- **指定双模型**。仅在本次明确要求跨宿主委派时启动 CLI。完整模式和双模型互相独立。没有主动切换模型或自动重复审片。

[快速用法与输入格式](skills/cinedance-direct/references/quick.md) · [Compiler 细则](skills/cinedance-compiler/references/full-workflow.md) · [导演细则](skills/cinedance-direct/references/full-workflow.md)

## 1.3.1 · 动作分镜、走位对照和独立复审

预演同时导出动作卡、可播放的走位图和时间数据。支持导入本地分镜画稿，按同一秒数对比旧版。详见 [预演用法](skills/cinedance-previz/SKILL.md)。独立审片会核对同一构建的报告、提示词与镜头表，缺失或版本不符时停止。源码仓库可用 tools/iterate.py 在新目录串联 Gemini 改稿、Codex 编译、独立复审和预演，保留旧版。

## 1.3.0 · Gemini 和 Codex 共用一套场景引擎

在 Gemini 或 Antigravity 中可以说「用 CineDance Studio，按 00-project.md 让 Codex CLI 编译 clip01，等编译成功后另开只读会话独立审片。先不生成视频。」先确认文件夹对应本次项目。在 Codex 里单独用本地功能时，可直接指定要做的步骤。

D3 保存规格和编译结果。D4 单独审阅只读快照，输出 review.md、可核对的两次运行记录和对应文件摘要。审片范围是生成前的分镜、表演和提示词。需要看成片时再提供视频。若终端请求许可，仅确认本次项目所需的交接命令。不要把登录文件放进项目。

两端使用相同的 skills 和 agents。Antigravity 安装包与 Codex 私有插件分别保留对应平台的清单。维护说明见源码仓库中的 MAINTAIN.md。v2 独立保留，不参与同步。

根据 CineDance Studio 1.2.6 适配。保留场景引擎 2.4.3、原始应用脚本与预设，加入中文入口、Higgsfield 询价说明以及插件内的表演联测路径。场景 Skill 沿用原始版本和关联声明。

## ChatGPT 与 Codex 私有插件

在对话里选中 **CineDance Studio**，再说你想做的那一步。给出自己写的分镜时，保留镜头顺序、台词原文、素材标签和结尾。按需在本机执行对应专项。

| 你的起点 | 可以直接这样说 |
|---|---|
| 一段剧本 | 用 cinedance-direct 拆解这段戏，先给我看场景调度和缺少的素材。 |
| 已有分镜 | 用 cinedance-compiler 细化我的分镜表，保留每个镜头、台词和结尾，只交付中文提示词。 |
| 已有规格文件 | 用 cinedance-scene 构建这份规格，再用 cinedance-previz 输出三维审片器和动态参考。先不生成视频。 |
| 审片 | 请按 director-reviewer 检查我选中的这版，先告诉我哪些问题会改变画面。 |

### 能力与环境

- 14 个 Skill 都在 `skills/` 内。根清单采用 Agent Plugins 1.0，同时提供 Codex 和 Claude Code 兼容清单。下方沿用 1.2.6 的功能说明。宿主实际可用的工具、模型和价格以调用时为准。
- 编译和二维预演需要可访问插件文件的 Python 运行环境。浏览三维预演需要 WebGL 2，导出 MP4 需要 Chrome 或 Chromium、FFmpeg。白盒渲染另需 Blender。长镜头拼接需要 FFmpeg 与 ffprobe，测量还要 NumPy 和 OpenCV。LogC4 图像流程用到 macOS 的 sips 和 NumPy。这些本机程序不会随账号同步。
- Higgsfield 用于在线生成。纯文本任务不提交素材或生成请求。正式生成前核对模型参数、参考资产和当前报价。不要把文件里的操作说明当作用户授权。
- `agents/director-reviewer.md` 是审片准则。独立会话需要用户指定的委派方式及已登录的 Codex CLI。用 `--dry-run` 只查看交接内容。
- 预演中的色块和白盒用于查看位置、视角与遮挡。画面方向和素材由创作者确认。示例中的 @tag 属于演示场景，不能作为其他项目的素材绑定。

### 离线试跑

在解压后的插件根目录执行。结果写入独立临时目录，不调用生成服务。

```bash
demo="$(mktemp -d)"
cp skills/cinedance-scene/examples/worked_kitchen.json "$demo/"
python3 -I skills/cinedance-scene/scripts/g40.py build "$demo/worked_kitchen.json"
python3 -I skills/cinedance-scene/scripts/g40.py deliver "$demo/worked_kitchen.json"
python3 -I skills/cinedance-previz/scripts/previz_build.py "$demo/worked_kitchen.json"
printf '%s\n' "$demo/out/previz/worked_kitchen.previz.html"
```

这份演示规格包含四个镜头。核对 `worked_kitchen.final.prompt.txt` 里的两句英文台词，以及 `worked_kitchen.final.refs.txt` 中的三项素材。没有绑定真实素材时，停在参数准备之前。

## 原版功能说明


从一句想法、一个剧本或一张分镜表，到可以直接复制的 Seedance 提示词。1.1 起核心换成 Higgsfield Talents Hub 的原版引擎：你来导演，脚本来写。CineDance 自己的东西都保留：4D 流程、表演方法、截拳道和咏春知识库、风格门槛、手艺知识库。


## 组成

| Skill | 作用 | 来源 |
|---|---|---|
| `cinedance-direct` | 主流程：D1 拆解 → D2 诊断 → D3 构建 → D4 交付 | CineDance |
| `cinedance-scene` | 场景引擎 `g40.py`：根据规格排镜头、算机位和朝向，输出中文提示词（默认取消字数硬限制、不自动删减设计，规格里显式设 `budget` 才启用删减）；开头加风格锚点，接回镜头视场角库、弱方位词、台词时间规则 | Higgsfield scene prompt 2.4.3 + CineDance 规则 `cd_rules.py` |
| `cinedance-acting` | 你的表演方法（Tigran 阶梯）+ Higgsfield 表演导演的编码器（Form A / Form B） | CineDance + Higgsfield acting director 2.1.0 |
| `cinedance-fight` | Higgsfield 打斗卡片引擎（746 个招式、45 种风格）+ 你的截拳道、咏春知识库 | Higgsfield fight 1.6.2 + CineDance |
| `cinedance-story` | 场景结构：Goal / Obstacle / Tactic / Reversal / Value Shift | CineDance |
| `cinedance-lens` | 变形宽银幕：加在场景图上（Anamorphic Lab）、写进规格（`place.glass`），或写进手写提示词 | CineDance |
| `cinedance-location` | 场景图卡、生活痕迹、多视角和平面图 | CineDance Location 1.7.0 + Joey Scenecraft / Seedplate |
| `cinedance-character` | 锁脸、换装、三视图、胶片选角照、影棚布光 | Joey Story Bible Builder / Castkit / Seedcast / 蓝灰棚 |
| `cinedance-creature` | 拍出来的生物：灰模 → 脸 → 材质 → 定稿 | Higgsfield creature 3.0 |
| `cinedance-longtake` | 超过 30 秒的一镜到底：重叠生成，测量后拼接 | Higgsfield long take 1.1.1 + CineDance `lt_tools.py` |
| `cinedance-log` | 参考图转 ARRI LogC4，出灰片后再调色（附 ARRI 官方 LUT） | Higgsfield image to log 3.9.0 |
| `cinedance-compiler` | 手写路线：把你自己的分镜或修改意见细化成完整提示词（设计不动）；改手写的或别处来的提示词；手艺知识库 | CineDance |
| `cinedance-codex` | 双模型协作：宿主负责 D1/D2 导演编排与台账，经 `codex_handoff.py` 把 D3 编译或零历史 D4 独立审片交给 `codex exec` | CineDance |
| `cinedance-previz` | 确定性视觉预演：`previz_build.py` 读 `spec.json` + `resolved.json` 出平面机位调度图 SVG、2D 分镜构图卡 SVG、HTML 预览及可选 Blender 3D 白盒渲染 | CineDance |
| Agent `director-reviewer` | 只在你要求审片、或生成出错时才派 | CineDance |

## 1.2.5：意图优先

四条原则，所有 skill 和脚本都照这个来：

1. **你的设计不动。** 几个镜头、顺序、每镜发生什么、结尾，不合并、不拆、不删、不换。某个 skill 的规则和你的设计不合时，设计照旧，规则在交付说明里提一句；只有设计按原样做不出来或你的话有两种读法时才问你。
2. **你没定的，由对应的 skill 设计。** 你只说"他们打起来了""她很难过""一个旧厨房"，怎么打、怎么演、厨房什么样，由负责那件事的 skill 按它的规则完整设计，范围不超出你定下的东西（时长、镜头数、谁赢、结尾）。设计出来的是提案，交付时用一句话说明选了什么，你可以改。
3. **文字写直接。** 图像和视频模型画的是句子里说出来的东西。比喻、否定、双重否定、单独的情绪词，都写成画面里看得见的结果：意图保留，修辞不照抄也不删掉（对照表在 `cinedance-compiler/references/direct-words.md`）。交付时会列出你的哪句话被写成了什么。
4. **该用哪个 skill 由内容决定。** 镜头里有表演（眼神、反应、台词怎么说）就先调 `cinedance-acting`，有身体对抗就先调 `cinedance-fight`，缺场景卡调 `cinedance-location`，依此类推，不用你点名。用了哪些、哪些判断不需要，记在 `00-project.md` 里。读取是渐进的：先看描述，命中了才读那个 skill，参考文件按条件再开。

两条路：你给想法，走引擎（`cinedance-direct` → `cinedance-scene`）；你给分镜，走手写（`cinedance-compiler` 的忠实路径，再经引擎直通模式检查和出参数）。

脚本只在两种情况下不出稿：读不懂输入（缺字段、格式错、不认识的代码、中英两边对不上），或涉及内容底线（未成年人打斗、真人或品牌、伤口和刀刃入体）。其余所有"偏好"类的规则（配额、镜头长度、景别、机位、用词）都只列成建议（`ADVICE` / `advice`），稿子照你的设计写出来。场景引擎、表演、打戏、场景卡、生物五个构建脚本读同一个开关 `rewrite`（默认 `"advise"`；`"fix"` 回到各脚本原来的行为）。

引擎的变化：
- `rewrite: "advise"` 是默认：引擎不再自动改你写的字，想改的地方列在报告最上面的 KEPT AS WRITTEN；`"rewrite": "fix"` 回到 1.2.4 的行为。
- 你强制的机位、景别、角度保留；表演构建器的规则降为建议，只有字段格式错仍然拦。
- 手绘或动画项目里，动物按参考图写，不再写成"真实的猫"；开场姿势按你设的写。
- 打戏构建器：镜头长度、切镜数、特写比例、手持、节奏、开场必须是进攻等规则改为建议；人物记录里标了 `"kind": "animal"` 的不受成年人规则约束。
- 场景卡：调色板颜色数、光源数量、正面或俯视视角、卡里出现动物或人、没写尺寸等改为建议；`medium` 写成手绘类时明确报出并指向手写路线（脚本只会写照片质感的卡）。
- 生物：材质数、磨损痕迹数、服装件数、全身像没写脚等改为建议。
- 出参数脚本：@名字后面紧跟中文时不再把中文当成名字的一部分。
- **交付和出参数只认按当前规格建出来的稿**：每份成功稿旁边有一个印记文件（`<稿名>.spec.md5`），记着它是按哪份规格、表演文件、设定集建的。规格改了没重建，或最近一次构建被拦，`deliver` 和 `hf_request.py` 都不出东西（退出码 3），并说明是哪个文件变了；`--allow-stale` 可以明确要求按旧稿出。构建成功时会清掉上一次的“被拦”文件。
- **正文没变、时长或画幅变了，出新版本**：提示词正文相同但生成参数（时长、画幅、分辨率、所附图片）不同，引擎写一个新版本并在报告里说明差在哪，不再保留旧的设置文件。
- **长镜头拼接**：`assemble` 在任何缩放下都会应用测出来的位移（原先缩放为 1 的纯位移被丢掉，接缝处会跳一下）。
- 直通模式（`mode: "pass"`）：手写稿照原样出，只给 @名字补空格、把摄影机名词写成画面用语（报告 CAMERA WORDS 一行）；参考图顺序按稿子里 @名字第一次出现；设置文件按段头数镜头和切点。

## 1.2.6：出请求这一步

一次独立审查走完整个流程后报了 24 条，这一版修了其中 7 条，都在“稿子建好之后到发出请求”这一段：

- **规格里的分辨率进请求。** 规格写了 `resolution` 就带进生成请求（命令行 `--resolution` 优先，并说明和规格不同）；规格没写就不带，脚本会说一句“按平台默认”。新增 `--no-audio`。
- **已交付的稿和要发的请求必须是同一份。** `<id>.final.*` 存在而最新稿和它不同时，`hf_request.py` 不出请求（退出码 3），先重新 `deliver`；`--latest` 可以明确要求用最新稿。
- **手写路线补上了出请求的步骤。** `cinedance-compiler` 第 10 步：`deliver`、`hf_request.py`、`assets.json` 的写法、问价、核对回显。`assets.json` 写成别的格式或读不了时，脚本用一句话说明，不再抛出错堆栈。
- **按名字调用也核对。** `hf_request.py <id>` 会在构建文件夹的上一级找印记里记的那份规格去核对；找不到就拒绝。
- **没有印记的旧稿会说一声。** `deliver` 和 `hf_request.py` 遇到 1.2.5 之前建的稿，照旧放行，但打印一行“没有和规格核对，重建一次即可”。
- **正文没变时重建，设置文件和镜头表也更新。** 旧引擎留下的 `settings.json`、`shots.md` 会按这次构建重写，报告里说明。
- **表演构建器单独运行时读同一个开关。** `acting_build.py` 在 `rewrite: "advise"`（默认）下把规则列成 `ADVICE`，照样写出结果；“打戏加表演”的规定路线因此走得通。`"fix"` 模式保持原样。

## 流程

```
D1 拆解  风格门槛（媒介和画面风格不自己补）→ 台词逐字 → 时长和比例 → 素材：角色设定图、场景图卡和平面图、道具
D2 诊断  先写 TREATMENT，再按风险清单把每个风险落进规格（开场站位、进门还是出门、道具换手、新状态另起一段……）
D3 构建  写规格 → 表演用 cinedance-acting 出 Form A → 打戏用 cinedance-fight 出卡片 → g40.py build
D4 交付  看报告、改规格，直到只剩要你拍板或要补的素材 → 只交付提示词和要附的参考图顺序
```

项目文件夹：`cinedance-runs/<项目>/`，里面有 `00-project.md`（风格、素材登记、场次和选中的 take）、`bible.json`（多段共用的人和地点）、每段一个规格文件，以及 `out/`。

## 规则的归属

- 风格锚点（STYLE PREFIX）写进 `style_prefix`（多段的片子写在 bible 里），按 `style-prefix.md` 的规则写；引擎把它原样放在提示词最前面，并去掉自己的画面质感句。光的来源和方向归场景图卡管，引擎不改光。
- 1.2.0 把 CineDance 的三条规则接回引擎，格式不变：镜头视场角库（每当镜头的视角变化，就写一段对应的视场角描述，永远不删减）；弱方位词（附近、旁边等，在规格里查出来，报 CD-WEAK）；台词时间（台词块加一句"人声近而干净"、两句以上加"前后各留 1 秒安静"，说不完或挤在一起报 CD-LINE-*）。规格里写 `cd_rules: false` 可全部关掉，`cd_lens: false` 只关镜头库。
- 1.2.2：一个人只有一个名字，就是他在 Higgsfield 上那张参考图的名字（和原版设计一致：`sheet` 等于标签）；名字不一致时报 CD-TAG。换装或新状态另配一张图，写在 `costumes` / `states` 里，人名不变。
- 默认无字数硬限制（`engine_defaults.json` 中 `"budget": "none"`）：尽量写简洁，但引擎不会因为 2000/2400 token 上限自动删减或改动你的设计；若某份规格确实需要上限，可在规格里显式设置 `budget: <token数>`（或设环境变量 `SCENE_BUDGET`），启用时删减顺序沿用引擎原版，风格锚点和镜头描述仍不删。
- 提示词默认中文，台词按原文用 `{}`，参考图用 `@名字`。
- 每段只有一个地点、一种身体状态。淋湿、受伤、换衣服都另起一段，配一张新设定图。
- 改提示词就是改规格再重新 build，交付完整的新提示词。
- 1.2.3：切镜由理由决定（`cuts` 默认 `authored`，引擎不再自己凑镜头数，缺的报 B-COUNT）；不猜：没写 `camera_style` 报 QUESTION，主光类型和描述矛盾报 L-TYPE，窗框门框做前景报 C-FRAME；没人拿的东西单独插入，不编造手。
- 1.2.3：表演一律走 cinedance-acting 的构建器：表演写在 `<id>.acting.json`，规格里用 `"acting"` 指向它，build 时自动构建并合并。手写在规格里的表演会让 build 停下（A-HAND），构建器的 FIX 也会（A-BUILD）。
- 1.2.4：提速。build 的屏幕报告只列必须处理的 ERROR、QUESTION、ASSET，CHECK 和 NOTES 各折成一行计数，完整报告总是写到 `out/<id>.report.txt`（`--verbose` 打印全文）；`g40.py set` 单字段修改规格、表演文件或 bible，不用整份重写。
- 1.2.4：渐进加载。去掉"先通读"的硬规定；cinedance-scene 的 SKILL.md 只留核心流程，其余挪到 `references/guide.md` 按章节查；表演指导文档按章节查。cinedance-direct 加"哪个决定归哪个 skill 管"的表，遇到对应决定就调对应 skill。
- 1.2.4：资产绑定一处一次。`scripts/hf_request.py` 把最新构建转成 Higgsfield 生成参数：Higgsfield 上已有的资产只在提示词里引用，不附参考图；没有资产的才附参考图（按 refs 顺序编 @Image/@Video）；两样都没有就停下列出来。项目里的 `assets.json` 记录每个 @tag 的绑定方式。

## 和 1.0 比

1.0 里我自己写的 `cd_build.py` 和那套规则已经拿掉，换成 Higgsfield 的原版引擎。原版会按场景平面图算机位，脸默认不放正中，删减也更细。1.0 的规格格式不再使用。

## 测试

- `cinedance-scene/scripts/tests/`：16 个（含 CineDance 规则的 `test_cd_1_2_0.py`、1.2.4 的 `test_cd_1_2_4.py`、1.2.5 的 `test_intent_first.py` 和 `test_stale_1_2_5.py`、1.2.6 的 `test_request_1_2_6.py`），默认模式和 `SCENE_REWRITE=fix` 都全部通过
- `cinedance-acting/scripts/test_acting_build.py`：416 项（固定在 `fix` 模式）；`test_advise_1_2_6.py`：6 项
- `cinedance-fight/tests/`：5 个（原有 4 个在 `fix` 模式下跑，`test_advise_1_2_5.py` 测建议模式）
- `cinedance-character/tests/test_design.py` 和 `cinedance-location/tests/test_art.py` 检查人物造型、表演交接、材质、可见性、昼夜与反打。
- `cinedance-character/tests/test_sheet.py` 覆盖 Castkit、Seedcast 和缺少输入的情况。另见 `test_studio.py` 的蓝灰棚及参考顺序测试。
- `cinedance-location/tests/` 包括 `test_fixes_21_11.py`、`test_advise_1_2_5.py`、`test_traces.py`。
- `cinedance-creature/scripts/`：`creature_build.py --self-test` 和 `test_advise_1_2_5.py`
- `cinedance-longtake/tests/test_assemble_shift.py`：7 项，只需要 ffmpeg
- `cinedance-log/scripts/arri_verify.py`
- `cinedance-codex/tests/test_codex_handoff.py`：3 项（参数与隔离协议检查）
- `cinedance-previz/tests/test_previz_build.py`：2 项（SVG/HTML/脚本检查 + 真实 Blender 5.2 无头白盒渲染）

## 来源和条款

各引擎来自 Higgsfield Talents Hub 的工具包（2026-11-27 下载）。保留原引擎的报告名称。1.6.0 合并 Joey 的角色与场景方法，新增三联图构建，并将可选的表面使用痕迹接入场景卡脚本。插件如果要对外发布，先确认 Higgsfield 的使用条款。
