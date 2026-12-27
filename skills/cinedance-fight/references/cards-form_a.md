# Form A in detail: how the cinedance-scene engine reads a fight

`scripts/fight_build.py` writes these beats from the exchange cards (SKILL.md §6) and lints the rules; this page says how the engine prints each field and what the cards must give it. A FIX names the card field to change: fix it in the cards and build again, never by hand in the output.

## A fight beat, field by field

```json
{"type": "hit", "who": "@dana", "with": "@rui", "to": "@rui", "t": 3, "contacts": 2, "power": "firm",
 "_codes": "MT-H1 → MT-K3", "target": {"en": "guard and ribs", "zh": "护架和肋部"},
 "do": {"en": "at 13.0s @dana jabs her lead fist into @rui's raised guard; then she kicks her rear shin across @rui's ribs under his raised elbow in a round kick, her standing heel turning toward him",
        "zh": "13.0秒时 @dana 前手一拳打在 @rui 举起的护架上；紧接着她后腿一记扫踢，小腿横踢在 @rui 举起的手肘下方的肋部，支撑脚的脚跟转向他"},
 "by": {"en": "her eyes go to his raised elbow", "zh": "她的眼睛盯住他抬起的手肘"},
 "why": {"en": "his ribs are open under that elbow", "zh": "他那只手肘下面的肋部露出来了"},
 "contact": {"t": 13.7, "on": "@rui", "part": {"en": "ribs", "zh": "肋部"},
             "cause": {"en": "@dana turns her whole body over her standing foot behind the shin", "zh": "@dana 以支撑脚为轴，整个身体压在小腿后面转过去"},
             "end": {"en": "@rui down on one knee, his right palm flat on the wet concrete, his elbow clamped to his ribs", "zh": "@rui 单膝跪地，右手手掌平按在湿水泥地上，手肘紧紧夹住肋部"}},
 "force": {"size": "full", "angle": "three_quarter"}}
```

| Field | How the engine prints it | Write |
|---|---|---|
| `do` | the ACTION line, first, as written | each event in its own clause, split by ";": the shot's first event at its second, the next as "then" (`seconds: "all"`: each at its second); each with its subject: limb, path, target, the body behind it (the library's `move` sentence fitted to the scene); every blow before the last carries the receiver's answer (the blow's `reaction`, else the library's, NOTE K-REACT) |
| `contacts` | 1: "One kick, one contact … that one contact is the whole exchange"; 2+: "Fight: @a attacks through @b's {target}; about N contacts in these D seconds" | the number of blows in `do`; the lint counts one blow per clause (L30). 1–2 contacts per shot (one or two events), blows 0.6–0.8 s apart; at least one shot with 2 contacts for any fall or knockdown |
| `contact.t`, `on`, `part` | "at {t}s the contact lands on @b's {part}" | the main (last) contact second; the receiver; the target in two or three words |
| `contact.cause` | "Body: {cause}; …" | the attacker's body behind the blow |
| `contact.end` | "… ends {end}" after the engine's reaction chain (the head gives way first, then the shoulders, then the hips; the feet slide a short way and stop on friction) | the reaction's end: where the receiver is, the weight, the guard |
| `power` | `tap`: "a light touch, not a blow"; `light`: the part hit gives and comes straight back (the head turns for a head blow); `firm`, `full`: the full reaction chain, the head first; it also caps the effort ladder of the face | always set: clean hits `firm`, a finishing blow `full`; weapon blows cap at `firm`, the finisher included; `light` only for a set-up jab, `tap` only for a touch or a hand disarm. The builder writes the engine's power from the part hit (below) and keeps the designed one in `_power` |
| `target` | the target words of a combination's fight line ("jaw, ribs and temple" by default) | for a beat of 2+ contacts: "ribs and thigh" |
| `by`, `why` | "@a plays to @b: … (why)" | one read before the blow (eyes, a foot set, a breath); required, or F-TASK. Its second sits inside the shot, before the first event, and prints ("at Ns": the engine's F-TASK) |
| `force` | the frame: size, angle, set-up, `on` (whose face the shot holds) | a card's own `force` (`on`, `size`, `angle`, `setup`) wins over the defaults; `on`: the receiver on the peak and on `close` / `tight` hit shots by default, an explicit `on` wins (`"force": {"on": "@driss"}` over the receiver's shoulder keeps the striker's face); defaults by the card: `close` + `three_quarter` for the peak, a `full`-power hand blow or a blow to the head (1.6.2: the last counted blow's target or the card's `part` names the chin, jaw, face, nose, mouth, cheek, temple, eye, brow, forehead, ear or head; 下巴, 脸, 鼻, 嘴, 颧, 太阳穴, 眉, 额, 耳, 眼, 头部); `chest` + `three_quarter` for other hand blows, traps and grabs; `medium` + `three_quarter` for a blow low on the body (`ots` or `along_arm` where a set-up stands behind a shoulder); `full` for kicks, sweeps, throws, falls and a card that is only `env` (`three_quarter`, or the engine's choice). Never `still` or a `locked` / `glide_*` move (K-CAMERA); a profile once at most (K-ANGLE) |
| `_codes` | nothing (a note) | the chain, resolved with `moves.py resolve` |
| `regime` (top level) | the camera regime of every shot | `handheld`, written by the builder; `static` or `smooth` is a FIX (K-CAMERA) |
| `close_word` (top level) | scene engine 2.4.3: the Chinese word of the size `close`, 特写 with `texie`, 近景 with `jinjing` (English unchanged) | `texie`, written by the builder (1.6.2); the cards' own `texie` or `jinjing` passes through, another value stops the build. `--beats` prints the beats only: a spec of your own sets it itself |

The engine adds by itself: the effort face of the attacker in each `hit` shot that sees the face (a ladder up to the blow's power; on the peak its top), the camera swing with the blow at the contact second (handheld scenes; the contact ≥0.3 s inside the shot), and one physics line for the whole clip:
- every `hit` beat a single contact: "One blow: … every body stays on its feet";
- any beat with 2+ contacts: "Hits: … every fall ends on the ground and stays there" and the fight law (each attack through a real target, a miss only from a physical redirect, the recoil loading the next attack);
- pad work: "a drill, not a fight".

So a knockdown or any fall needs a shot with `contacts` 2.

## Stunt fights: `fight: "stunt"`

Every fight spec carries top level `"fight": "stunt"` (pad work keeps `"pads"`). With the stunt variant of the engine it swaps four lines (details: `references/cards-stunt.md` §3): the FORMAT fight camera (inside the fight, behind the attacker's shoulder, each cut on an impact), the contact's support clause (the feet stumble a step or two and plant again), the PHYSICS hits line (whole-body give, bodies stopped dead on walls, cars, machines and doors, loose things falling, fatigue) and the fight law (bursts and pauses, travel, close and dirty). An engine without those lines builds the spec with its standard lines.

| Stunt design | Field |
|---|---|
| a body driven into the place | the hit and the thing's answer in `do` ("her back thuds into the guest's door and the door bangs in its frame"); the drive as `blocking.moves` items to a spot named for the place ("with his back slammed on the brick beside the steel door") |
| the pause after the big hit, and the face after the last fall (CHECK K-AFTERFACE) | a `listen` beat on the struck one (a card `{"type": "listen", "attacker": <the one who fell>, "receiver": <the other>, "t": 2, "frame": "close"}`), `force: {"size": "close", "angle": "three_quarter"}`, `do` with the breath, the push-up off the thing that was hit and the eyes finding the other at a second, `by` the jaw setting |
| the long struggle | two grab shots of 2–3 s, the same grip from two sides (no blow words; "thuds into", "drives him back", "pushes against"): the lunge and the grip in the first (`chest`), the drive of 2–4 m and the slam into the place in the second, `force: {"size": "full"}` (in a narrow place `"setup": "W"` with `"angle": "walk_side"` or `"high_down"`) |
| the cut after the impact | the big contact at +1.0 to +1.5 s of a 3 s shot (`power: "full"`, `close`), its `contact.end` the first give; the fall or the crash it causes in the next shot (`env`, `full`; K-PEAK) |

## Timing windows

Clip seconds from 0; shots (cards) in whole seconds, 2–3 s each, summing to `dur` (K-SHOT); ten cuts or more per 30 s (K-CUTS). No opener: the first shot starts at 0 s and is already an attack; an `opener` in the spec is a FIX (K-CAMERA: the engine's opener is a locked wide).

| Shot | Event window (from the shot's start) | Holds |
|---|---|---|
| 2 s | +1.0 s | one event: a blow, a grab, a hit on the place |
| 3 s | +1.0 to +2.0 s | one or two events (two blows 0.6–0.8 s apart, a grab and one pull, a blow and a hit on the place); the peak by +1.5 s |

The peak's blow and a `full` contact sit at least 1.5 s before the cut (by +1.5 s in a 3 s shot), so the peak shot is 3 s and holds one blow; its fall or crash is the next shot. The read sits inside its shot, before the first event. A shot with a blow or a grab opens on a move: its first event, a step of its people (`blocking.moves`, `t0` or `beat`; a move running through the cut counts) or the read, by +0.6 s after the cut (CHECK K-GUARD); a blow, a parry (`contact: false`) or a grab step there is a K-WINDOW FIX, so the footwork goes in `blocking.moves`. An event outside its window is moved by the engine (F-CUT, a NOTE). Plan 15 s as six shots (3 + 3 + 2 + 2 + 3 + 2), 30 s as eleven shots or more.

## Distance and footwork

- The plan's spots set the distance; the engine prints "about N steps from @b" (one step = 0.75 m) from them. Kicking range: spots ~1.4 m apart; punching ~0.9 m; trapping and clinch ~0.5–0.7 m; under 0.4 m is B-CLOSE.
- A step in or out is a `blocking.moves` item: `{"who": "@rui", "to": "west_in", "t0": 9.2, "t1": 9.6, "how": {"en": "one short step in off the back foot", "zh": "后脚蹬地往前一小步"}}`. A walk is ≤2 m/s; a burst entry faster than that says "dashes" in `how` (B-FAST).
- `start.faces` the opponent; a fighter knocked to a knee gets the posture in `contact.end` ("down on one knee, one palm on the floor").

## Grabs, struggles, releases

A card with `grab` and no blow (a grab, a clinch, a sword bind) builds as `type: "confront"` with `with` set to the receiver: the engine prints its grip and pulls as written and invents no blow (a `hit` beat whose words miss the engine's grab list got a made-up "Fight: … attacks through jaw, ribs and temple" line). The builder adds the grip's weight as its own clause, in the words of the grab's kind, read from the grip, the pulls and `open`, or set by the card's `grip`: `drive` ("the legs behind the push drive and the feet giving ground skid"), `drag` ("the dragged body slides along the floor and catches on it"), `anchor` (a hold on the place: "the arm locks straight and the shoulder takes the strain"), `clinch` ("each pull is answered a beat later"), `control` (a hand on a limb: "the held arm strains against it"), `dive`, `tie`, else `grip` ("the feet driving and skidding under it"); a turn in the air in `world: "zero_g"`, a sway in `"underwater"`. None says "together": `cinedance-acting` reads that as a chorus (A-UNISON). Write: the grip with the hand, the place and the second ("at 9.0s @tomas's right hand clamps around @mei's lead wrist"), one pull in the same shot (a longer struggle over two shots), with directions and seconds, the weight on the heels, the release in the next shot (a strike, a turn, the hand opening). Keep blow words (hits, strikes, punches, slaps, blocks, parries) and the engine's hit verbs ("throws him", "kicks at", "tackles") out of a grab beat (K-GRAB). A clip of grabs only (beat 1 a grab, no blow anywhere, or `struggle_only: true`) needs no attack in beat 1.

## The part hit and the blow's name
The engine's `firm` and `full` lines move the head first, its `light` line moves only the part hit, a clip of taps closes as pad work, and a single blow is named from the first blow word of `do` (English first, then Chinese: 拳 a punch, 踢 a kick, 肘 an elbow, 撞上 or 砸在 a slam, 推 a shove). The builder writes for that after its lint (a NOTE each):
- K-PART: a single blow on an arm, a hand, a leg or a held thing that holds (a staff block) plays `light`; a beat of several blows ending there keeps its power: end it on the head or the body, or split it;
- K-OBJECT: a single blow on a held thing whose reaction sends it out of the hand ("knocked spinning out of her hand") plays as `confront`, the thing's flight added to `do`;
- K-TAP: a clip whose only blows are taps plays them light;
- K-NOUN: a Chinese target word (手肘 → 臂弯) or a hit on the place (撞上 → 撞到) that would name the blow is said plainly; any other misnaming is a NOTE: name the striking part in the en `do` with the engine's word (a punch, a kick, "elbows @b", "knees @b", a slap, a shove), or a plain "blow" for a palm, a forearm, a shoulder or a weapon.

## Weapons

- The weapon is a `things` record (`name`, `tag`, `design`, `scale`) and a prop with `holder` and `states` rows at every change: `[{"en": "gripped by the handle", "zh": "握着把手"}, 0, 9.4, {"en": "in @tomas's right hand", "zh": "在 @tomas 右手里"}], [{"en": "lying flat", "zh": "平躺着"}, 9.4, 16, {"en": "on the concrete floor", "zh": "在水泥地上"}]`. A disarm with no row keeps the weapon in the hand (F-STATE).
- A weapon blow lands on a guard, a blade, a forearm block or a padded target (shoulder, thigh) with `power` capped at `firm`, the finisher included; a hand disarm is `tap`. A blade stops at the guard, passes in front of the body or is stripped; a firearm's muzzle points across the frame past the body.

## The Chinese side

| Field | Shape |
|---|---|
| `do`, `by`, `why`, `end`, `contact.part`, `contact.cause`, `contact.end`, a move's `how`, the plan's words | `{"en": "…", "zh": "…"}` |
| `who`, `with`, `to`, `t`, `contacts`, `power`, `force`, `_codes`, `contact.t`, `contact.on` | one value |

- The same blow, limb, target and second on both sides: `"at 5.8s"` → `"5.8秒时"`; every @tag as in `en`, with a space after it.
- Common words for the body and the blows: 前手拳 lead fist, 后手直拳 rear straight, 勾拳 hook, 上勾拳 uppercut, 扫踢 round kick, 低扫踢 low kick, 正蹬 push kick, 侧踹 side kick, 膝撞 knee, 肘击 elbow, 掌根 palm heel, 护架 guard, 前脚 lead foot, 后脚 rear foot, 支撑脚 standing foot, 胯 hips, 肋部 ribs, 下巴 jaw/chin, 大腿外侧 outside of the thigh.
- Positive Chinese: what is there, no 不, 没, 别, 无 for an absence; no 像, 好像, 仿佛, 似的 (similes); common characters (the engine flags rare ones such as 漉: write 湿的).

## Words that render badly in fight fields

- "as if", "like a": the engine cuts similes; a library `move` sentence that carries one is copied as its mechanics only ("both palms half-raised in front of the chest, the body bladed half-sideways").
- "flurry", "exchange blows", "rains punches": the engine reads an exchange and invents contacts; name each blow.
- "slaps" in a parry ("her palm slaps his arm down"): counted as a slap blow; write "presses his forearm down".
- "blocks", "parries" inside a grab beat: read as blows (K-GRAB).
- Blow nouns inside a grab beat ("his elbows", "hooks her arm", "fists"): they draw a strike. In a grab, clinch or scramble write "forearms", "upper arms", "hooks a hand behind", "the legs folded", "hands"; keep the strike nouns for the strike beats.
- Blood, wound, cut, bruise words: rewritten or flagged (F-SCAR, F-DAMAGE); the result goes in the posture.
- Camera words in `do`: the engine writes the frame and the camera; `do` holds only what the bodies do.

## Codes to clear at the source

F-TASK (a `hit` beat with no `by`), F-CUT (an event outside its window), L30 (a contact count that does not match the blows in `do`), B-FAST (a step too fast), B-CLOSE (spots too close), B-CARDVIEW (a forced `setup` on a full shot: drop the `setup`), B-SIDE (a forced set-up across the line), F-SEEN (a hand or prop act in a chest-up frame), F-STATE (a weapon change with no prop row), F-ZH-CHAR, F-LANG, and any QUESTION.
