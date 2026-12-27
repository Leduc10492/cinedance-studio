# Worked examples

Reference outputs that show the expected density, structure, and restraint. Every prompt body here is Simplified Chinese; multi-shot design drafts give each shot an approximate time range; performance is inline unless the example says why the full `ACTING TASK` is used; `STYLE PREFIX` sits after the shots and before `AUDIO`; the delivery is the prompt alone, and a style question is the only text that may come before it. These examples predate the field-of-view library, the per-shot lighting lock, and the weak-word table: take structure and density from them, and lens, light, and position wording from those modules. They illustrate the method; do not copy their content, wording, or shot counts into unrelated tasks.

## Example 1 — DIRECT MODE from a vague request (live-action story beat)

**User:** 帮我写一个视频提示词：深夜，一个女人在出租车上收到一条消息。

**Internal design (not shown in the prompt):**

- intent: emotional beat with a small discovery; feeling = quiet shock turning into held grief; use = story scene
- defaults: about 10 seconds, 3 shots (recorded in the brief, not delivered)
- style gate: the request names neither medium nor look, so ask before designing
- dramatic question: what does the message say to her? The audience never reads it; her reaction answers it.
- turn: she reads the message
- ending image: her face turned to the window, city lights sliding past, holding back tears
- space: taxi back seat; she sits by the window that is on screen right when shot from the front passenger seat; the only warm source is the phone
- cameras: front passenger seat looking back (medium); top-down insert on the phone; same side as shot 1, tighter on her face
- performance inline: one silent character, so no `ACTING TASK`; her reason to hold it in (the driver) is one glance in shot 1, and the turn carries two cues
- crew check: hook = phone light as the only warm source in a cool frame; contrast = medium, insert, close-up; specific detail = a cracked screen protector; the camera holds after the turn

**Style question (before the design):** 画面风格还缺两项：1）媒介：写实真人 / 2D 动画 / 风格化 3D？2）整体色调：冷蓝夜色配暖色点缀 / 低饱和胶片感 / 你有参考图也可以直接发。

**User:** 写实真人，冷蓝夜色，胶片感。


**Prompt:**

```text
SCENE CONTEXT
深夜，出租车后座。一个女人收到一条消息，读到一半停住了；她不想在司机面前失态，把涌上来的眼泪压了回去，最后把视线转向窗外，一动不动。

SHOT 1（0–3.5s）
出租车后座中景，机位在副驾驶座位置朝后拍。女人坐在画面右侧，肩膀靠着画面右边的车窗，外套领子立起，望着前方出神。窗外的城市灯光一道道掠过她的侧脸，冷蓝和琥珀色交替。她膝上的手机屏幕亮起，暖白光从下方照亮她的下巴。她先抬眼朝前排看了一下，像在确认司机没在留意她，才低头去看手机。

SHOT 2（3.5–6s）
手机特写，俯拍。手机握在她右手里，屏幕保护膜右上角有一道细裂纹。拇指向上滑动，屏幕的光映在指甲上；屏幕内容在浅景深里虚成一片，无法辨认。拇指滑到一半，停住不动。

SHOT 3（6–10s）
她的面部近景，机位仍在前排同一侧，画面右侧留出车窗和窗外流动的灯光。手机光仍从下方照着她的脸。她的呼吸在吸气中途停住，眼眶里慢慢聚起泪水，没有落下；她把视线从屏幕上挪开，转向窗外，像要在流过的灯光里找一个能盯住的点。镜头不动，光斑继续掠过她静止的侧脸，直到结束。

STYLE PREFIX
Style：写实真人实拍，胶片感：细腻的颗粒均匀铺满画面，暗部的颗粒更明显，锐度柔和，高光边缘略微晕开。Lighting：低调夜景，反差中等；曝光以暖光照亮的皮肤为准，屏幕和街灯的亮处柔和滚降，不硬切成白块；脸上只有朝光的一侧亮，另一侧落进冷色阴影，暗部能看清轮廓。Color：大面积是低饱和的冷蓝夜色，琥珀色街灯和暖白屏幕光是仅有的暖色，只落在人物的脸和手上；肤色在暖光下保持自然。Camera：标准视角，透视自然；景深较浅，窗外的灯虚成柔和的圆形光斑。

AUDIO
车内低沉的发动机声和轮胎碾过湿路面的声音贯穿全程，窗外远处偶尔传来模糊的车流声。SHOT 1 结尾，手机震动一次，<短促的嗡声贴着她的膝盖>。SHOT 3 她停住呼吸时，车内环境声变得更轻，只留下她一次压住的呼气。无对白，无配乐。
```

Why it works: the style came from the user's answer, not a default, and lives only in the prefix; performance stays inline because one silent character carries it, with her reason to hold back shown as one glance at the driver and the turn written as two cues, not a list; every shot has an approximate time range and one change; screen sides are stated as screen sides (the window is on screen right in shots 1 and 3). One dramatic question, one turn, a motivated warm source against cool ambience, a concrete detail (the cracked protector), shot sizes that tighten toward the turn, an ending that holds, and sound that thins at the moment of impact.

## Example 1B — DIRECT MODE, design stage (live-action, spaces first)

**User:** 海边小镇的女生睡过头，错过了渡轮。实拍，90 年代胶片质感，4:3，Kodak 5279。

**Design stage (internal, not in the prompt):**

- style gate: medium (live-action) and look (90s film, 5279, 4:3) are supplied; no question needed
- spine: will she make the ferry; turn = the ferry horn; ending image = her hand gripping the quilt, about to throw it off
- space: small upstairs bedroom in an old wooden house; the bed's long side runs along the window wall, so the window is beside her; casement window with a thin cotton curtain half open; the slope of roofs, the pier, and the sea are visible through it from the bed; a wooden stool with the alarm clock at the bed head; door diagonally opposite the bed foot
- cameras: clock close-up level with the stool; wide from the doorway so bed and window share the frame; close-up from the bed-head corner by the window so the window light falls on her face; the ferry as her POV through the glass, never a focus pull behind her head; back to the close-up for the reaction
- performance inline: one sentence at her glance toward the door


**Prompt:**

```text
SCENE CONTEXT
清晨，海边小镇的老木屋。一个二十出头的女生睡过了头，被渡轮的汽笛惊醒，发现船已经离岸。她先是慌，又怕楼下的人听见，压低了声音，最后抓住被子准备冲出去追。

SHOT 1（0–2s）
特写，机位低，与床边木凳齐平。凳面上一只红色老式双铃闹钟正在响，清晨的阳光从画面左侧斜照过来，背后的床和被子虚成一片浅色。一只手从画面左侧伸进来，一巴掌按停闹钟，然后搭在闹钟上不动。

SHOT 2（2–5s）
全景，机位在房门边，略高于床面，朝床和窗户拍。床的长边贴着窗户那面墙，薄棉布窗帘拉开一半，窗外是过曝的晨光。被子里鼓着一团人形。远处传来渡轮汽笛，被子里的人猛地坐起，被子滑到腰间。她二十出头，短发睡得乱翘，穿一件松垮的旧 T 恤。

SHOT 3（5–6.5s）
近景，机位在床头一端靠窗的墙角，斜对着她。她转头看向画面左侧的窗户，窗光正面照在她脸上，视线在外面搜寻。

SHOT 4（6.5–9s）
她的主观镜头，隔着窗玻璃朝坡下看。前景是高低错落的屋顶，一路斜向坡底的码头和海面。一艘白色渡轮已经离开栈桥，船尾拖出一道白浪，慢慢开远。镜头轻微手持晃动。

SHOT 5（9–13s）
回到 SHOT 3 的机位和景别。她盯着窗外，随即朝画面右侧远处的房门瞟了一眼，像是在确认楼下的人有没有听见。她的手抓紧被角，画面停在这里。

STYLE PREFIX
Style：写实真人实拍，90 年代电影胶片质感，Kodak 5279，颗粒明显，在暗部和天空里更粗，锐度柔和。Lighting：反差中等；人物朝光的一侧亮、背光的一侧暗，过渡柔和；窗外过曝的亮处带一点泛光，高光柔和滚降；黑位略微发灰，暗部不死黑。Surface realism：皮肤能看到毛孔和细小绒毛，布料能看出织纹和褶皱。Technical：4:3 画幅。

AUDIO
清晨的海鸥和海浪声贯穿全程。SHOT 1：<机械闹钟的金属铃声>，按停后戛然而止。SHOT 2：坡下传来<一声低沉悠长的渡轮汽笛>。SHOT 5：<手抓紧被子的布料声>。无对白，无配乐，无字幕。
```

Why it works: the room was built first, so every camera stands somewhere real and every sight line exists; the look and what is seen are joined by cuts (close-up, POV, reaction), not a composite frame; performance stays inline because one glance carries it; the last shot has room for the glance and a held ending image; no line is invented, because the user gave none; the prefix states only what the user supplied (no invented gauge, filter, or palette; the aspect ratio sits in `Technical` because the user asked for it); every sound effect is marked with `<>`; the draft is the prompt, with only the sections it needs.

## Example 1C — DIRECT MODE, dialogue two-hander (full ACTING TASK)

**User:** 傍晚天台，姐姐告诉弟弟她要走了。台词——姐姐：「我下个月走。」弟弟：「哦。」实拍，暖橙夕阳，约 10 秒。

**Design stage (internal, not in the prompt):**

- style gate: medium (live-action) and look (warm sunset) are supplied
- spine: how does he take it; turn = his "哦"; ending image = she looks back at the skyline
- space: flat roof; a low concrete ledge in front of the railing; the two sit side by side on it, facing away from the railing; the sun is low behind them
- cameras: all three on the same side of the line between them: a two-shot from the middle of the roof; his profile from her side; her profile from his side
- performance: dialogue between two characters, so the full `ACTING TASK` (`performance.md`); the shots keep only where the bodies are and what they do


**Prompt:**

```text
SCENE CONTEXT
傍晚，居民楼天台。姐姐告诉弟弟她下个月要走，弟弟只应了一声；两个人都把它当成一件小事，谁也没有再多说。

SHOT 1（0–3s）
双人中景，机位在天台中央，朝栏杆方向拍。姐弟并肩坐在栏杆前的水泥台上，背后是落日和楼群；姐姐在画面左，弟弟在画面右，低头剥着一个橘子。姐姐望着远处开口。

SHOT 2（3–6.5s）
弟弟的侧面近景，机位在姐姐那一侧，贴着她的肩膀边缘朝他拍。他低着头，双手剥橘子。

SHOT 3（6.5–10s）
姐姐的侧面近景，机位换到弟弟那一侧朝她拍，夕阳从她背后斜照过来，勾出头发边缘。她转过头，朝镜头这一侧的弟弟看了一眼，再转回去看远处。镜头不动，直到结束。

ACTING TASK
SCENE DIRECTION（两人共同的、没说出口的方向）：把这件事当成小事说完，谁也别让对方难受。

姐姐（表演在眼睛上）：
MOTIVE：她怕弟弟觉得自己被丢下。
GOAL：把话说出口，同时看清他到底怎么想。
OBSTACLE：她自己也舍不得，多看他一眼就会露出来。
TACTIC：说话时只看远处，说完才去看他，看一眼就收回。
Moment to moment:
— "我下个月…" — 眼睛盯着远处的楼，像在说一件和天气差不多的事。
— SHOT 3 他应声之后 — 先看他的手有没有停，再看他的脸；他没抬头，她的嘴角动了一下又压平。

弟弟（表演在手上）：
MOTIVE：他不想让姐姐走得有负担。
GOAL：撑住，不问她能不能不走。
OBSTACLE：这句话来得太突然，手比他先有反应。
TACTIC：眼睛一直留在橘子上，用剥橘子把自己稳住。
Moment to moment:
— SHOT 2 听到那句话 — 手停住，眼睛仍看着橘子。
— "哦。" — 手重新动起来，比刚才慢。
视线始终落在任务对象上，眼神聚焦、有神，自然眨眼。

STYLE PREFIX
Style：写实真人实拍，锐度适中，暗部有细微噪点，发丝和布料边缘清楚。Lighting：反差中等；阳光照到的一面发暖，人物边缘带一圈柔和的亮边，背光的一面保留层次，不死黑；天空亮处柔和滚降，不过曝成白。Color：暖橙色占画面大部分（天空、被晒到的墙面和皮肤），阴影里偏灰蓝；饱和度中等，暖色最饱满的地方在发丝和肩膀的亮边上。

AUDIO
天台上的风声和楼下远处的车流声贯穿全程。SHOT 1：姐姐望着远处，语气平常地说：{我下个月走。} SHOT 2：停了一下，弟弟低着头应：{哦。} <橘子皮撕开的细小声音>。无配乐。
```

Why it works: the full section is used because two characters share a dialogue; both push one unspoken direction for different reasons; the shots hold blocking only, the tasks hold the eye-work, and `SCENE CONTEXT` does not restate the motives; each cue sits where the task shows (his hands stop, her mouth), one per beat; the lines are in `AUDIO` in `{}` and keyed in the task by their first words; all three cameras stay on one side of the line.

## Example 2 — DIRECT MODE, single shot mood piece (2D animation)

**User:** 动漫风，夏天傍晚的教室，安静的感觉。

**Internal design:** the user supplied the medium (动漫风) but not the look, so ask only for the look. Mood piece, single held shot with one small change; 2D hand-drawn grammar; the change is light and wind; a person is optional. Choose one student to give the eye a subject. Ending image: curtain settles, light deepens.

**Style question (before the prompt):** 媒介按动漫风来。色调想要哪种：暖橙夕阳配淡紫阴影 / 清淡的低饱和日系 / 浓烈的高饱和晚霞？

**User:** 暖橙配淡紫。


**Prompt:**

```text
SCENE CONTEXT
夏天傍晚，空无一人的教室里只有一个女生坐在窗边发呆。一阵风吹起窗帘又落下，夕阳的光慢慢变深，一切安静下来。

SHOT 1
教室内固定机位中远景，略低于视平线。画面左侧是一排窗户，夕阳从窗外低角度斜射进来，在木桌和地板上投下长长的暖橙色窗格光影，房间右半边沉在偏紫的阴影里。一名短发女生独自坐在靠窗倒数第二排，侧身朝向窗外，一只手托着脸颊。白色窗帘被风吹起，缓慢鼓起又落下，光束里的微尘随之轻轻翻动。女生的发梢随风晃了一下后静止。镜头自始至终不动；结尾时窗帘落回原位，窗格光影在桌面上略微拉长、颜色变深。

STYLE PREFIX
Style：2D 手绘动画，线稿干净、粗细均匀；角色用平涂底色加一层硬边阴影，只在褶皱处再加一层更深的阴影；背景是带水彩笔触和纸纹的手绘画面。Lighting：阴影是设计好的色块，边缘清楚，不用渐变；朝光的边缘有一道细细的高光线。Color：暖橙色的光照占大部分，阴影统一偏淡紫，不用黑色压暗；饱和度中等偏高。Camera：动作按一拍二的节奏呈现，关键姿势停留到看得清。

AUDIO
远处断续的蝉鸣和操场方向隐约的人声贯穿全程。窗帘鼓起时有<一阵轻柔的布料摩擦声>。无对白，无配乐。
```

Why it works: a held frame kept alive by one motivated change (wind) and moving light; one carrier of place (window grid shadows); medium grammar written once; no invented story; only the missing style item was asked.

## Example 3 — DIRECT MODE, product film

**User:** 给一款冷萃咖啡做个短视频，高级一点。

**Internal design:** "高级一点" is a goal, not a medium or look, so ask both under the style gate. Transformation / product hero; feeling = cool, clean, premium; three shots: material detail, pour, hero frame. Exact label text stays in a prepared reference or post-production. No music unless the brief asks for it.

**Style question (before the prompt):** 1）媒介：写实广告实拍 / 风格化 3D 渲染？2）色调：深色极简（黑灰配咖啡棕）/ 明亮清爽（白底配冷色）/ 有品牌色卡可以直接发。

**User:** 写实广告，深色极简。


**Prompt:**

```text
SCENE CONTEXT
一支冷萃咖啡的产品短片。冰块落进空杯，咖啡倒入、慢慢平静，最后咖啡瓶和这杯咖啡一起停在画面中央。

SHOT 1（0–3s）
深色石材台面上的微距特写，一颗冰块缓慢旋转着落入空玻璃杯底，杯壁上凝结的细小水珠在侧面的柔和白光里闪亮。背景是近乎全黑的深灰。

SHOT 2（3–7s）
侧面中近景，玻璃杯居中。深棕色冷萃咖啡从画面上方倒入杯中，液流在冰块间分开、打旋，细小气泡上升到液面。一道窄长的白色轮廓光从画面右后方勾出杯子和液体的边缘。倒入停止，液面晃动后逐渐平稳。

SHOT 3（7–10s）
产品中景，咖啡瓶站在玻璃杯左侧，两者立于同一台面。镜头从右向左缓慢弧形环绕约四分之一圈后停稳，顶部柔光在瓶身形成一条干净的纵向高光，台面映出两者淡淡的倒影。最后保持静止构图。

STYLE PREFIX
Style：写实商业广告实拍，画面干净锐利，没有噪点，细小的水珠和气泡都能分辨。Lighting：大面积柔光配一条窄的轮廓光，反差高；背景压到接近纯黑，物体边缘被一条干净的亮线勾出，高光不炸开。Color：约六成近黑的深灰，三成深咖啡棕，一成冷白高光；整体饱和度低，只有咖啡棕带颜色。Camera：从微距到中景都保持透视平直、不变形；景深浅，焦外干净；运动缓慢平稳。

AUDIO
安静的室内底噪。SHOT 1 冰块落入杯底，<一声清脆的冰块撞击玻璃声>；SHOT 2 咖啡倒入时<持续的液体流淌声和冰块轻微碰撞声>，停止后余下<几个细小的气泡声>；SHOT 3 只有极轻的环境声。无对白。
```

Why it works: each shot has one job; materials and light carry the "premium" feeling instead of adjectives; the orbit is motivated by presenting the product; exact text is kept out of generation.

## Example 4 — COMPILE MODE local edit

**User:** 第二个镜头改成从她肩膀后面看手机，其他别动。

**Correct behavior:** replace only the SHOT 2 camera position and framing (over-the-shoulder from behind her right shoulder, phone in soft focus beyond the shoulder edge, screen content still unreadable). Keep SHOT 1, SHOT 3, AUDIO, and the cracked-protector detail unchanged. Return the revised SHOT 2, or the full prompt if the user expects a paste-ready whole. Do not redesign other shots, re-run the design stage on them, or add new craft content.

## Example 5 — Re-coverage: same action, new camera

**User:** 用这条选定的打斗视频（@video_1），动作完全不变，换成低角度和隔着物体拍的机位。

**Correct behavior:** bind the source under `ACTIVE REFERENCES` with a PROXY MAP. The source owns everything the fighters do; the prompt owns only the camera. Do not re-describe the choreography beat by beat; name only the landmarks the new cuts land on.

```text
ACTIVE REFERENCES
@video_1 — 动作源。INHERIT：两人的每个动作、站位、时间点和结果（同一秒、同一位置、同一结局）。TARGET-OWNED：机位、景别、镜头高度和剪辑点。人物外貌以 @char_adam_video_v1 为准。

FORMAT MODE
同一场打斗的重新覆盖，五个镜头，硬切。

SHOT 1
低角度广角，机位贴近地毯，隔着茶几上的玻璃酒瓶向上拍。两人在酒瓶虚焦的轮廓后交手，第一记重拳落下时硬切。
……
```

## Example 6 — Continuation from the last frame

**User:** 用平台的延展功能接着这条片段往下生成：他把对手按倒以后站起来喘口气。

**Correct behavior:** start from the source's final frame. Restate only what the join needs (positions, grip, light, wardrobe), then the new events. Do not redesign the room or restate identities in full.

```text
SEGMENT 1
紧接源片段最后一帧：同一房间、同一光线，两人仍在红色沙发前的地毯上，Adam 单膝压住对手的肩膀，右手仍扣着对方手腕。镜头保持源片段末尾的手持高度。

SEGMENT 2
对手不再挣扎。Adam 松开手腕，撑着膝盖站起，外套下摆随动作落下。镜头缓慢推向他的脸，他胸口起伏两次后呼吸放缓。
```

## Example 7 — Blocking diagram as staging only

**User:** 附上一张俯视站位图（@image_1），两个人按图上的位置开打。

**Correct behavior:** the diagram controls starting positions and directions only. State that once under `ACTIVE REFERENCES`; camera and look come from the prompt and the other references.

```text
ACTIVE REFERENCES
@image_1 — 俯视站位图，只决定起始位置和朝向：Victor 在红沙发正中前方，Adam 在门一侧、茶几另一边，两人相距约两米半。不作为机位或画面参考。
@loc_room_victor_sofa_v1 — 房间布局、材质和现有光源。
```
