# MOVES CATALOG v2 — Canonical JKD Movement Dictionary (Seedance-proof)

Purpose: the user names a movement using ANY alias — the skill resolves it to the Chinese snippet below (the prompt body is always Simplified Chinese) and incorporates it into the prompt, adapting it to the character (gender, lead hand), opponent, camera, and shot size.

## WRITING LAWS

1. **Do NOT put terminology in the prompt body.** “Bai-jong,” “pak sao,” and “jeet tek” are noise with unrelated priors for the model: it does not know the terms and produces default movie kung fu. Only body geometry goes into the prompt: which limb, from where, along which path, to where, and what happens to the target. Terms belong in the user's choreography breakdown and in this catalog as lookup keys.
2. **Zero prohibitions.** Naming something in a prohibition summons it (“no high kicks” produces a high kick; “zero windup” produces a windup). All locks are affirmative: 「全程所有踢击都在腰带高度以下」, 「手臂第一个看得见的动作就是已经在路上的那一拳」.
3. **States, not transitions.** Describe the strike already travelling + the physics of its consequences (head snaps back, body folds). Do not write preparation (“draws back,” “gets ready”) at all.
4. **Every strike carries the target's reaction** — without explicit physics, the model “misses” the contact.
5. **Stance belongs in the first frame**, with full geometry (entry S1); in later shots, name it briefly as 「窄窄的侧身站姿」 only where the stance is visible again (same words each time; do not re-describe the geometry).
6. **An uncommon strike relies on three layers** (the law that “an image anchor is stronger than a description”): (a) a familiar visual anchor the model has certainly seen in its data — backhand slap, tennis backhand, mule kick, stamping a door shut, hammering a nail; (b) an explicit striking surface — which part of the fist/foot touches the target FIRST, where the palm and fingers point; (c) the target's reaction agrees with the strike's VECTOR — a backfist sends the head SIDEWAYS, a straight punch sends it backward, a side kick sends the body straight back. A mismatched reaction “retrains” the model back into an ordinary punch.

**Global style lock** (written once, in Chinese, as a sentence inside the first fight shot; not a separate section and not repeated at the end):
`全程所有踢击都在腰带高度以下；每一拳都走一条短促的直线，从护架上双手原本停着的位置直接打出，肢体第一个看得见的动作就是出击本身；两次交手之间，他以窄窄的侧身站姿完全静止；整场打斗是短促的直线和长久的静止。`

---

## S — Stances and Behavior

**S1. Bai-jong (Fighting Stance)** — stance, on-guard, combat stance
`他几乎侧身对着对手，右肩和右脚在前，两脚略宽于肩，后脚跟离地一指高，膝盖微屈，重心落在两脚前掌上，带着轻而持续的弹性。前手半伸着悬在肩膀高度，后拳贴在下巴旁，两肘靠近肋部，下巴内收，目光越过前肩稳稳盯住对手，脸上平静，看不出情绪。`

**S2. Concealed Stance** — conciliatory posture, “I don't want to fight”
`他的两只手掌半抬着悬在胸前，像是在安抚对方——身体却已经斜成半侧身，右脚滑到前面，膝盖放松，重心落在前脚掌上。`

**S3. Stop-Still (Broken Rhythm)** — pause, freeze, stillness
`他收回到窄窄的侧身站姿，完全静止——双脚踩实，双手定在护架上，只有眼睛越过前肩跟着对手。这份静止保持了整整一秒。`

**S4. Early Stance (Classical School)** — young Bruce, 70/30
`他向后坐在后腿上——七成重心压在后腿——上身几乎正对前方，一只拳头立在胸口正中，拳面竖直、拇指朝上，前臂沿着身体正中一条看不见的线摆着。`

## F — Footwork

**F1. Push shuffle** — advancing shuffle, shuffle
`他的后脚蹬地，整个站姿向前滑进一小步，前脚贴着地面擦过去，两脚间距不变，侧身的形状不变。`

**F2. Step & slide** — step and draw the rear foot up
`他先迈前脚、再跟后脚，一步一滑地向前，耐心地缩短距离，站姿始终完整。`

**F3. Pendulum** — pendulum, retracting the leg
`他的前腿迅速收回到后脚旁边，对手的低扫腿扫过一片空气——同一口气里，前腿又摆回前方，带着他直接进入反击。`

**F4. Burst** — explosive entry, surge
`他从完全静止中一个爆发式的滑步跨出整整一米——像击剑手的弓步突刺——上身保持水平，一拍之内已经进到出拳距离。`

**F5. Circling / sidestep** — circling in an arc, leaving the line
`他踩着又小又快的击剑式碎步，沿一条弧线绕着对手移动，始终正面朝着他。` / `最后一瞬，半步把他带离攻击线——那一拳贴着他的脸颊一掌宽的地方擦过，他的双脚仍稳稳踩在身下。`

**F6. Hovering** — floating, springing lightly
`他悬在前脚掌上，膝盖带着轻而持续的弹性，头始终滑行在同一个高度——蓄着劲，绷着，几乎不动。`

## H — Hands

**H1. Straight lead** — lead straight, strike #1
`他的前拳就从护架上悬着的位置直接打出——一条直线打到对手下巴，拳面竖直、拇指朝上，肘在拳头后面展开，一个短短的滑步把体重送进这一拳。对手的头猛地向后一仰；对手还在踉跄，他的手已经回到护架上。`
Reaction: head snaps back, two steps backward / sinking down.

**H2. Finger jab (bil jee)** — jab to the eyes
`他的前手以指尖领先刺出——手掌张开，四指并拢、绷直，指尖像矛尖一样刺向对手的眼睛——这是整场打斗里最长、最快的一击。对手猛地向后一缩，双手捂向脸，眼睛紧紧闭上。`

**H3. Lead hook** — hook with the lead hand
`直拳之后，他的前臂一屈，贴身勾向下颌侧面，肘保持下沉，上身只转了几度——一个又短又紧的弧。对手的头向侧面一甩，膝盖一软。`

**H4. Backfist** — basic backfist
`他的手臂向外横甩出一道反手弧线——动作和反手扇耳光一样，只是手握成了拳——拳背，也就是戴手表表盘的那一面，抽在对手太阳穴上，掌心朝下、朝向自己。对手的头随着这一击向侧面一歪；手臂沿原来的弧线弹回。`

**H5. Snapping backfist** — whipping wrist snap
`他的手从护架上横着一抖，一记短促的反手弹击——拳背领先，掌心朝下——拳背抽在对手鼻梁上，像把指尖的水甩出去，同一拍里手已回到护架。对手的头向旁边一偏，眼里泛出泪水。`

**H6. Heavy backfist** — “club,” finisher
`他的整个上身拧转，带出一记大幅度的反手横抡——像握着拳头打一记网球反手——拳背像棍子一样砸在对手下颌上。对手的头向侧面一甩，整个人转了四分之一圈，倒下。`

**H7. Straight blast** — chain straight punches along the center
`两只拳头轮流沿着对手胸口和脸部正中的一条直线连续捣出——拳面竖直、拇指朝上，两肘擦着自己的肋部，双手像踩自行车踏板一样交替，一秒三拳——同时双脚用小碎步不断向前压。对手连连后退，双臂乱挥，仰面摔倒。`

**H8. One-inch punch** — inch punch (on request)
`他的拳头一开始就已经贴在对手胸口——随后胯、肩、腕同时一抖，对手双脚离地，向后飞出去，撞进货架。`

**H9. Shovel hook** — “shovel” to the liver
`一记短促的上兜勾拳，从一掌宽的距离挖进对手浮肋下方，拳面半朝上。对手侧着身子，绕着挨打的那一点折了下去。`

**H10. Cross** — rear straight
`他的后拳紧跟在前拳之后笔直打穿过去，胯随之一拧，落在前拳刚刚打开的那条线上。`

**H11. Hammer fist** — hammer
`他的拳头抬起再落下，像锤子砸钉子——握紧的拳头靠小指一侧、柔软的拳底，砸在对手低下去的后颈上。`

**H12. Elbow** — elbow strike
`胸贴着胸，他的手臂一折，肘尖划出一道又短又平的弧线，扫过对手下颌。对手的头向旁边一甩，人踉跄着撞到墙上。`

## K — Legs (All Below the Belt by Default)

**K1. Side Kick to the Knee (Jeet Tek)** — stop-kick to the knee
`他的上身向后侧倾，前腿膝盖提起，腿向侧面笔直蹬出——胯翻过来，脚掌外缘和脚跟领先，脚尖横向指着画面一侧——蹬在对手前腿膝盖的侧面，整个踢击都在膝盖高度以下，像把一扇矮门一脚踹上。对手的膝关节一折，人向前栽倒。`

**K2. Side Kick to the Body** — “launcher,” finisher
`他滑步进身，上身后倾，前腿膝盖收向胸口，腿向侧面在腰部高度笔直蹬出——脚跟领先，脚尖横向指着画面一侧，胯和肩从肩膀到脚跟撑成一条直线——蹬在对手胸骨上，像一脚踹开一扇沉重的门。对手双脚离地，笔直向后飞出两三米，撞进木箱堆，身体绕着被踢的那一点折起来。`

**K3. Oblique kick** — stomping kick to the shin
`他的前脚向前下方跺出，横着踩在对手小腿胫骨上，一路刮下去，踩碾在脚背上。对手那条腿一软，塌了下去。`

**K4. Hook kick** — low round kick
`他的前腿弹出一记短促的弧线踢，落在对手腰带高度的肋部——脚背和小腿下段平着拍在身体上——腿沿同一条弧线甩进去、收回来，胯只抬起几度。对手绕着挨踢的地方弯下腰，一只手臂夹住侧肋。`

**K5. Jeet juk tek** — intercepting stop-kick
`进攻者的前脚刚刚离地，主角的前腿已经向侧面笔直蹬出——脚跟领先，上身后倾——脚掌正好迎上对方迈步中的膝盖。这次进攻还没成形就垮了，进攻者自己的前冲力把他送上了那只脚跟。`

**K6. Leg cut** — cutting the supporting leg beneath a round kick
`对手的扫踢刚抬起来，主角身体一沉，胫骨横切在对手支撑腿的小腿高度——支撑腿被扫掉，对手仰面重重摔在地上，那一脚踢在半空就散了。`

**K7. Knee** — knee strike from a hold
`双手扣住进攻者的后颈往下拽，迎向抬起的膝盖；膝盖撞上心窝，对手瘫下去，四肢着地，张着嘴喘不上气。`

**K8. Spin back kick** — spinning rear kick (on request)
`他以前脚为轴转身，后背朝向对手半拍，后脚脚跟像骡子尥蹶子一样笔直向后蹬进对手腹部——沿一条直线捣出，一圈干净的转身，落脚时已重新面对对手。`

## T — Trapping and Interceptions

**T1. Pak sao** — slap-deflection + strike in one beat
`他的后手掌把进攻者护着的手臂向下、向内一拍，压住——同一瞬间、同一拍里，前拳从打开的空当穿进去，打在下颌上。一个动作，两只手同时在做事。对手的头向后一仰，被压住的手臂还困在下面。`

**T2. Lop sao** — wrist pull + meeting strike
`他的手扣住进攻者的手腕，猛地向下拽过自己的胯侧——肘收到肋边，胯顺着拉力一转——对手脸朝前栽过来，正撞上已经从反方向打来的短拳。拉和打落在同一个点上。`
Reaction: body is jerked forward and down, falling past the hero.

**T3. Jao sao** — flowing around a block
`他出击的手碰上对方的格挡，贴住不退，绕着它划一个又小又紧的圈，沿新露出的空当继续打向脸部——一条连贯不断的路线。对手的头被这记绕进来的拳打得向后一顿。`

**T4. Jut sao** — jerking the guard down
`他的手指勾住对手前臂上沿，向下一拽一掌宽——有半拍的时间，对手的脸完全露出来，另一只拳头就打在上面。`

**T5. Stop-hit** — interception with a strike (the style's DNA)
`进攻者的肩膀刚开始为挥拳蓄力——就在这一瞬间，主角的前拳已经打在他的下巴上，直线赢了弧线。那一挥停在半路，进攻者自己向前的体重让这一击加倍。`

**T6. Parry + hit** — deflection and strike in one beat
`他的后手掌把来拳推偏一掌宽，同时前拳走更短的直线先一步打到——拨和打在同一拍里完成。`

**T7. Chi sao** — sticky hands
`两人的前臂在手腕处粘在一起，绕着小圈滚动，重心来回交换——随后他从接触中爆发出来，一记立拳从滚动的内侧冲出，打在对手胸口。`

**T8. Trap Series (Gates)** — chain of traps
`两拍之内三次手上的争夺：他的手掌把对方护架拍下去，另一只手抓住手腕一拽，腾出来的拳头抽在太阳穴上——拍、抓、打，每一下都为下一下打开门。`

## G — Holds, Throws, and Groundwork

**G1. Takedown Through Lop Sao** — pulling down to the ground
`拽手腕的那一下正赶上对手自己的踉跄——主角的脚扫掉他的前脚踝，他从主角身旁栽过去，脸朝下摔在柏油路面上，手臂还在主角手里拖了一拍。`

**G2. Armbar** — standing elbow lever
`他把对方打来的手臂搭过自己的前臂，撬直，反着关节锁住肘部；对手被压得跪下去，手臂僵直地困在那里。`

**G3. Escaping a Hold** — striking a “low-cost” target
`他没有去掰对方的手，而是一脚跟平平地跺在抓着他的那只手上——手指一下子弹开。`

## W — Weapons

**W1. Against a Knife** — disarming
`他一个利落的斜步让开刀的路线，前脚低低地戳在持刀者前腿的膝盖上——那一刺在半途垮掉。他的双手同时扣住持刀的手腕，肘压在被控住的前臂上，刀从弹开的手指间掉下去，在湿柏油路面上滑出去。他把对方推开，重新侧身站定，静止。`

**W2. Against a Stick/Bat** — entering inside the swing
`棍子还没抡起速度，他已经进到挥击的内侧，前臂顶住进攻者的上臂二头肌，拳头在同一个动作里打到——棍子的弧线在他肩膀后面落了空。`

## D — Training Scenes

**D1. Pads** — focus mitts
`手靶上的击打声一对一对地炸开——持靶的人不断变换角度，立拳打进去又弹回来，组合之间脚步滑动。`

**D2. Wooden dummy** — wooden training dummy
`他的前臂绕着木人桩的三根桩手打着圈噼啪作响——手掌拍击，手腕勾带，一记低踢闷声踢在桩腿上——木头和皮肉敲出又快又有节奏的鼓点。`

**D3. Isometrics** — straps, static holds
`他顶着一条固定的皮带发力，拳停在伸出一半的位置，手臂发抖，前臂上的筋一条条绷起——整整三秒，然后松开，长长呼出一口气。`

**D4. Clap Drill** — exploding on a signal
`他松松地站着，目光放松——击掌声一响，他猛地向前爆发，一拳，回声还没散，人已经重新静止。`

**D5. Bruce's Push-Ups** — on two fingers
`每只手只用两根手指和拇指撑地做俯卧撑，身体绷成一块直板，带着控制的颤抖慢慢下降。`

**D6. Shadowboxing** — fighting an imaginary opponent
`他一阵一阵地打空击——三下快得模糊的出拳，定住半秒，侧向一滑，再补一下——节奏断续、无法预料，每一击都带着嘶的一声吐气。`

---

## Resolution Rules

1. the user names a movement using any alias or code (“intercept T5, finish with K2,” “pak sao → backfist”) — find it here and insert the Chinese snippet, adapting hand/gender/target/environment/shot size. Always preserve the user's movement order.
2. Check the sequence against the SKILL.md checklist (interception, reaction physics, stop-stills between exchanges). If it breaks canon, do what was requested + add one line: “The canonical version would be this.”
3. No movements named → choose from patterns P1–P6 (choreography-patterns.md).
4. One beat = one movement = one frame event. Full S1 stance in the first frame; in later shots use the short name 「窄窄的侧身站姿」 where the stance is visible again.
5. Fight style lock — once, in Chinese, inside the first fight shot (see the top of this file).
6. Put the sound of every impact into the prompt's closed AUDIO list; otherwise the strikes are silent.
7. Shot size determines the snippet: kicks require legs in frame (「双脚入画，两人全身在画面内」); trapping reads in medium three-quarter view; a finisher that launches the target requires space behind them — specify the landing obstacle.
