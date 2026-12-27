---
name: cinedance-fight
description: "Designs fights for AI video (Seedance 2.5 and similar) so they render: who attacks whom at which second, each move by its code from a library of 45 styles (boxing, Muay Thai, Jeet Kune Do, Wing Chun, karate, taekwondo, BJJ, MMA, folk wrestling, kendo, fencing, sticks, blades and more), limb, path, target, contact second, reaction, distance, shot size. Delivers (A) cinedance-scene spec beats in English and Chinese, built from exchange cards by script, or (B) fight paragraphs for a hand-written prompt. Also transcribes the user's reference video. Every fight gets the stunt layer: bodies driven into the place, burst-pause-burst with one long struggle, weight, dirty grabs, short handheld shots inside the fight, close on the contact. Use it for any fight, sparring, pad work, grab, struggle, disarm or stage-combat weapon scene, and when fights look polite, float, freeze or miss contacts. Драка, бой, поединок, схватка, спарринг, захват, хореография драки. Adults only; stage combat only."
metadata:
  version: "1.6.2"
---

# cinedance-fight

The video model draws a fight well when each blow is **one limb on one path into one target at one second**, the body behind it is named, the partner's reaction follows the blow's direction and weight, the feet and the distance are written, and each shot is short (2–3 s, one or two events), handheld and sized to its beat: close on the contact, full for a kick or a fall. This skill designs that, move by move, and hands it on as spec fields for `cinedance-scene` (form A) or as paragraphs for a hand-written prompt (form B). That skill's engine builds the prompt; this skill never writes the final prompt itself.

## 1. Intake

Settle from the brief:
1. **Who fights whom, why, and who ends on top.** The want of each fighter toward the other ("to get inside her kicks"), the outcome of each exchange, the last image.
2. **Styles.** One per fighter, or a mix by request; a style shapes the guard, the footwork and the moves picked.
3. **Length, aspect, place.** The place's plan sets the distance (§3). One place and one physical state per generation.
4. **Register.** A fight, a sparring match, pad work (`fight: "pads"`), a drill, a grab and struggle, a weapon duel. A reference video of the user's own: §9.

Ask one question only when the outcome or who attacks first is unclear. Everything else takes a default; name it in the delivery note.

## 2. The move library and codes

`references/moves/` holds every move: `index.json` (styles, prefixes, aliases) and one `<style>.json` + `<style>.md` per style. Each entry: `code`, `name`, `kind`, `move` (one drawable sentence: limb, path, target, the body behind it), `contact` (how it lands, and when it applies), `reaction` (typical options).

- **Code form:** category letter + number. S stances and behaviour, F footwork, H hands, elbows and head, E Wing Chun elbows, K legs and knees, T trapping, parries and defence, G grabs, throws and ground, W weapons and props, D drills and forms.
- **Bare codes are Jeet Kune Do** (H1, K2, T5; JKD-H1 is the same). Every other style carries its prefix: BOX-H1, MT-K1, WC-H1, BJJ-G1. In a mixed chain each move keeps its own prefix: `BOX-H1 → MT-K1 → H1`.
- `python3 -I scripts/moves.py list` (styles), `list BOX` (one style), `show MT-K1`, `resolve "BOX-H1 → MT-K1" WC-T9` (in order, aliases resolved; exit 2 names an unknown code). Resolve every chain before writing it.
- A code is an index, never prompt text: the prompt gets the entry's `move` sentence fitted to the scene (which hand, which target, which second), as mechanics only: drop any simile in it ("as if …"). A move with no code is written in words and marked `(no code)` in the notes; never invent a code.

## 3. Design method: the exchange card

Plan the fight as exchanges. For each one, write a card before any field:

| Slot | What to settle |
|---|---|
| who → whom, second | the attacker, the receiver, the contact second (clip seconds) |
| code, limb, path, target | `MT-K3`: the rear shin, a rising arc, the ribs under the raised elbow |
| body behind it | the hip turning over, the rear foot pushing, the standing heel turning |
| contact | where it lands and with what: shin on ribs, knuckles on the jaw, palm on the forearm; a parry or a miss is also a contact event (the arm pushed off line, the fist passing a palm's width from the cheek) |
| reaction | direction (with the force), weight from the part hit (a head blow: the head first, then shoulders, then hips; an arm, a leg or a held thing: that part gives, or the thing flies), recovery (a step back, a knee down and a palm on the floor, the guard back up) |
| effort | the attacker's body effort; the face effort is added by the engine in `hit` shots |
| distance, footwork | punching range ~0.9 m, kicking range ~1.4 m, clinch ~0.5 m; the step in or out with its seconds |
| frame (the shot size) | `close` (or `tight`) for the peak and a blow to the head; `chest` for body blows, traps and grabs; `medium` for a blow low on the body; `full` for kicks, sweeps, throws, falls and a hit on the place; one `wide` at most, for the place. The angle from the side of the blow (§4 rule 5) |
| cause | the read that starts it: the eyes on the open target, the dropped hand, the weight on one leg |

A card is one shot: 2–3 s, one or two events. Then chain the cards: each exchange grows out of the last one's recoil and end position (the end of one card is the start of the next); the fight escalates to one peak and resolves.

## 4. What makes fights render

1. **Tempo and density.** A card is one shot of 2–3 s with one or two events (blows, grab steps, hits on the place; K-SHOT, K-EVENTS); blows 0.6–0.8 s apart; ten cuts or more per 30 s (15 s: six shots, such as 3 + 3 + 2 + 2 + 3 + 2; K-CUTS). A combination of three blows is split over two shots; the long struggle runs over two shots of the same grip (§4b). At least one shot with 2 contacts for any fall or knockdown (the engine's fight law).
2. **A contact second for every blow.** Each blow lands at a second written in its card, inside its shot; the receiver's reaction starts on that second. A blow with no second blurs into a flurry.
3. **The reaction matches the direction and the weight.** A hook turns the head sideways; a straight snaps it back; a body kick folds the trunk around the shin; a low kick dips the knee. The size of the reaction matches the power: a jab moves the head, a full round kick drops a person. Nobody flies metres from a hand.
4. **Feet and distance written.** Where each fighter stands (the plan's spots), how far apart, which foot steps where, and where the weight sits after the blow. Each step in or out is a move with its seconds.
5. **The size follows the beat; the angle comes from the side of the blow.** `close` or `tight` for the peak and for a blow to the head (chin, jaw, face, nose, mouth, cheek, temple, eye, brow, forehead, ear, head); `chest` for body blows and grabs; `medium` for a blow low on the body; `full` for kicks, sweeps, throws, falls and a hit on the place (the feet and the floor in frame); one `wide` at most, for the place. At least 30 % of the shots `close` or `tight` (K-SIZE; `chest` does not count: in a fight the engine's `chest` drew a face 0.15–0.18 of the frame height, close to `medium`); `medium` is no default. After the last fall, throw or hit on the place, a 2 s `listen` card close on the one who went down (CHECK K-AFTERFACE). The angle from the side of the blow: the attacker three-quarter with the struck side toward the lens (`three_quarter`, the builder's default for hand blows and grabs), or over a fighter's shoulder along the line of the blow where a set-up stands behind it (`ots`, `along_arm`); a profile (`profile`, `two_profile`) is one option, once at most (K-ANGLE); a new set-up each shot. The close shot holds the face that takes the blow: on the peak and on every `close` or `tight` hit shot the builder writes `force.on` = the receiver (a `chest` hit is left to the engine, §11). Forced set-ups keep one side of the line between the two fighters; the camera crosses it only on a motivated beat (K-AXIS, §6).
6. **One or two events per shot.** A combination longer than two contacts is split over shots, each with its own size and angle. The spectacle (the fall into the vat, the crash through the stall, the finishing blow) gets a shot of its own: the peak card ends on the blow and its first give, the fall or crash is the next card (K-PEAK).
7. **One attacker at a time.** With several opponents, each one enters, attacks, is answered and leaves at written seconds; nobody waits in line in the frame.
8. **Each second changes something.** A held tangle of arms or a frozen clinch reads as a still; every second of contact carries a pull, a turn, a knee, a release.
9. **The fight starts in shot 1, and every shot starts on a move.** The first shot starts at 0 s and is already an attack. In every shot with a blow or a grab the first event, a step in, a feint or a shuffle (`blocking.moves`) or the read, comes by +0.6 s after the cut, the first contact from +1.0 s (CHECK K-GUARD: on renders a still guard held 1–2 s at the start of a shot). No `opener` (the engine's 1 s service opener is a locked wide: a FIX, K-CAMERA), no establishing shot, no circling standoff over 1 s.
10. **Power.** Always set `power` on a blow: clean hits `firm`, a finishing blow `full`; weapon blows cap at `firm`, the finisher included; `light` only for a set-up jab, `tap` only for a touch or a hand disarm.
11. **Camera: handheld and live in every shot.** The camera rides inside the fight and is knocked by each blow. No `opener`, no still or locked shot (`force.still`, the moves `locked`, `glide_along`, `glide_side`), `regime` handheld (the builder writes it; another regime is a FIX, K-CAMERA). The builder leaves `camera_style` as the spec sets it (the engine's `poetic_handheld` is handheld too).
12. **Seconds stay in the cards.** Every event keeps its second in its card (the lint's windows read them); `do` prints the shot's first event at its second and the next one as "then" (`seconds: "all"` keeps every second), and the read keeps its own second (the engine's F-TASK wants it): a shot reads as action, never as a list of seconds.

**What renders badly → what to write:**

| Renders badly | Write instead |
|---|---|
| "a flurry", "rains blows", "they exchange blows" | 1–3 named blows, each with limb, target and second |
| the art's term ("a teep", "pak sao", "jab-cross") | the entry's `move` sentence: limb, path, target, body |
| somersault, flip, a body flying with straight legs | a tip-over: a hand and a knee to the floor; a fall ends on the ground and stays there |
| a kick in a chest-up frame | `full`, the standing foot and the floor in frame |
| the contact behind a back or a shoulder; both fighters in profile shot after shot | the side of the blow: over the attacker's shoulder onto the face that takes it, or from the target along the line of the blow (`ots`, `along_arm`); a profile once at most |
| every blow in a knees-up medium or chest shot | `close` on the face that takes a blow to the head and the peak; `chest` for body blows |
| the struck face never seen after the fall | a 2 s `listen` card close on the one who went down (K-AFTERFACE) |
| a guard standing still at the start of a shot | a step in, a feint or the read by +0.6 s (K-GUARD) |
| a reaction bigger than the blow | the reaction sized by `power` and by the target |
| the same guard reset before every attack | each attack grows out of the last recoil; the guard comes back on the move |
| the attacker's face mid-strike in a close-up | the attacker's effort in the body; the close-up on the face that takes the blow |
| a list of seconds in every shot (2.0 s the eyes, 2.2 s the jab, 2.9 s the cross) | one or two events per shot: the first at its second, the next "then" |
| a still opener, a locked shot, a smooth glide | handheld in every shot, knocked by each blow |
| the fall or the crash inside the shot of the blow | the blow in its shot, the fall or crash in the next |
| wounds, cuts, blood | the result in the posture: a hand clamped to the ribs, a knee down, the guard lower |

## 4b. The stunt layer (every fight)

A fight travels through a place; never two people trading techniques in a void. Full rules: `references/cards-stunt.md`.
1. **Environment.** Two or more hits on the place in 15 s (wall, car, door, table, machine, chairs); it shakes, tips or falls. Spots along a path: each burst ends metres away.
2. **Rhythm.** Burst, pause, burst, and one long struggle, in shots of 2–3 s: 15 s = six shots (such as 3 + 3 + 2 + 2 + 3 + 2); the long struggle runs over two shots of the same grip, from two sides.
3. **Weight.** Each hit moves the whole body: a stumble, a recovery; fatigue grows.
4. **Dirty.** Grabs on clothes and neck, a headlock, a caught kick, a drive into the place (grab beats).
5. **Camera inside.** `fight: "stunt"`, handheld in every shot; the big hit at +1.0 to +1.5 s of a 3 s shot, at least 1.5 s before the cut, which comes on the stumble after it; the fall or crash it causes in the next shot; a `listen` close-up of the struck face where the fight pauses and after the last fall; the travel shot `full`.
6. **Character.** Each fighter's style and body choose the moves.

## 5. Weapons and safety

- **Adults only.** Every fighter is an adult and reads adult.
- **Stage combat.** A stick or staff meets a stick, a forearm block or the floor; a weapon blow lands on a padded target (shoulder, thigh, guard), `power` capped at `firm` (§4). A sword meets a blade or a guard, or is disarmed; **a blade never enters a body**: it passes in front, stops at the guard, or is stripped from the hand. A firearm stays a prop, its muzzle past the body; the fight is the control and the disarm.
- **No blood, gore or wounds.** The result lives in posture, breath and the place that was hit. Never work around a platform's content filter; never resend a refused request: change the scene.
- A weapon is a prop: give it a `things` record and `props.<thing>.states` rows at each change (drawn, disarmed, on the floor).

## 6. Form A by script: cards → builder → video spec

Form A needs `cinedance-scene`, a separate skill, to turn the spec into the prompt. Without it, offer form B (§7), or deliver the spec from `fight_build.py --out` and say it still needs that engine. Only `--acting` needs `cinedance-acting`.

1. Write the exchange cards (§3) as `exchanges` in a cinedance-scene spec that holds the people, the place with its plan and spots, `cast`, `dur`, `aspect`, `blocking` and `want` (shape: `examples/*.cards.json`).
2. `python3 -I scripts/fight_build.py fight.cards.json --out fight.json` (`--beats` prints only the beats to paste into a spec; `--check` lints). It resolves every code through `scripts/moves.py`, writes the beats and sets `fight: "stunt"` (`pads: true`: `"pads"`).
3. Build `fight.json` with `cinedance-scene` (`python3 -I <that skill's folder>/scripts/g40.py build fight.json`, and `--lang en`; `g40.py` is not in this skill); clear F-TASK, F-CUT, L30, B-FAST, B-CLOSE, B-CARDVIEW and F-SEEN at the source (in the cards).

| Card | Builds |
|---|---|
| `attacker`, `receiver`, `t` | `who`, `to`, `with`; the beat in whole seconds |
| `code`, `contact` (second), `target`, `do`; or `blows` [{code, t, on, do, reaction, by, contact: false, sep}] | `do`: `open` (the start state), then each blow at its second in its own clause, each blow before the last with its `reaction`; `contacts` (the attacker's blows: a partner's move takes `by`, a parry `contact: false`); `contact.t`, `part`; `target` of 2+ |
| `read` [t, en, zh], `why` | `by`, `why`: the read before the blow |
| `body`, `reaction` | `contact.cause`, `contact.end` (default: the library's) |
| `power` | `firm` by default (§4 rule 10) |
| `frame`, `angle`, `setup` | `force` (default size: `close` for the peak, a `full`-power blow or a blow to the head (the last counted blow's target or the card's `part`: chin, jaw, face, nose, temple …; 下巴, 脸, 鼻, 太阳穴 …), `chest` for other hand blows and grabs, `medium` for a blow low on the body, `full` for kicks, throws, falls and a card that is only `env`; default angle `three_quarter` for hand blows and grabs; `on`: the receiver, on the peak and on `close`/`tight` hit shots where every counted blow is the attacker's, never in pad work; a card's own `force.on` wins) |
| `force` {`on`, `size`, `angle`, `setup`} | `force` as written, over the defaults above. `on` = whose face the shot holds: an explicit `on` wins over the receiver default, e.g. `"force": {"on": "@driss"}` on a card shot over the receiver's shoulder keeps the striker's face (scene engine 2.4.2 reads `on`) |
| `cross` | `true`: the camera crosses the line between the fighters in this shot (`blocking.cross`); `false`: never here (K-AXIS) |
| `env` [t, en, zh] | a hit on the place, its own clause in `do`, naming the thing (a mark of the plan, a wall, a car); a card with only `env` and no `type` (the fall into the vat, the crash through the stall) builds as `confront`, with no strike of its own |
| `grab` [[t, en, zh], …], `grip` | a grab, clinch or bind: the grip, two pulls, no blow; built as `confront` (printed as written) with the weight line of its kind, read from its words or set by `grip`: `drive`, `drag`, `anchor` (a hold on the place), `clinch`, `control` (a hand on a limb), `dive`, `tie` |
| `peak`; `type` | the deciding beat; a `confront` or `listen` card passes through |

A blow with no `do` gets the library's `move` sentence fitted to the pair (both named) and a Chinese template; a code whose text makes no clean sentence asks for `do` (K-DEFAULT). Builder fields: `world` (`ground`, `zero_g`, `underwater`: drift or drag in the default reactions), `struggle_only: true` (grabs only: beat 1 needs no blow), `seconds` (`"anchor"` by default: the shot's first event at its second, the next "then"; `"all"` keeps every second in `do`). The built spec gets `regime: "handheld"` and `close_word: "texie"` unless the cards set them (`close_word`: "texie", scene engine 2.4.3 writes the size `close` as 特写; "jinjing", 近景 as before; `--beats` prints the beats only, so a spec of your own sets it itself). `want` and `props.<thing>.states` take "en" or {"en", "zh"} (a list there is converted). **Chinese is the default build:** every text is "en" or ["en", "zh"], the same blow, limb, target, second and @tags on both sides (a space after each @tag); `references/cards-form_a.md`.

The builder lints the rules as FIXES (exit 2, nothing written): a shot 2–3 s with one or two events (K-SHOT, K-EVENTS); 1–2 contacts per shot, 0.6–0.8 s apart; ten cuts or more per 30 s (K-CUTS); at least 30 % of the shots `close` or `tight`, one `wide` at most (K-SIZE); the peak blow `close` or `tight`, its fall or crash in a shot of its own (K-PEAK); a profile once at most (K-ANGLE; the same set-up twice in a row is a NOTE); handheld: no `opener`, no still or locked shot, `regime` handheld (K-CAMERA); beat 1 an attack; `power` known, weapon blows capped at `firm`; a fall only with a beat of 2+ contacts; no blow word or noun in a grab; stage combat (a blade meets a blade, a guard, a staff or the knife arm, never enters a body; no wounds; a weapon has a `things` record); each hit on the place named; each event in its window (≥1 s after each cut, beat 1 included; ≥1 s before the next cut; a peak or `full` contact ≥1.5 s before it; the read inside its shot, before the first event); a read per blow; the frame; adults (18+); real people, screen titles, brands (K-NAME); a negation or a camera word anywhere the skill writes. A stunt fight carries a hit on the place (`env`) per 15 s, a FIX (a NOTE without the stunt flag); two is the aim; a fall, a throw or a body driven into a named thing of the place ("stumbles back into the grey van", a `detail` beat of the fall into the vat) counts as one with no `env` (NOTE K-ENV names them). A step ≤2 m/s; faster says "dashes" in `how` (B-FAST). Two CHECKs are advice (exit 0, printed before the NOTEs): K-AFTERFACE, the fight ends on a fall, a throw or a hit on the place (the last shot with a contact is `full`, a kick, a sweep or a throw, a hit on the place, or its reaction a fall) and no later shot holds that person's face `close` or `tight`: add a 2 s `listen` card close on them; K-GUARD, a shot with a blow or a grab whose first event (the read, a step of its people in `blocking.moves`, a grab step, a blow) comes over 0.6 s after its cut: open it on a step in, a feint or a shuffle (a `blocking.moves` row; a blow with `contact: false` before +1.0 s is a K-WINDOW FIX) or bring the read there. Worked specs (built 1.6.2 from their `.cards.json`, each with a 2 s `listen` card close on the one who fell; not built with the engine since 1.6.1): `examples/dock_fight.json` (boxer against kicker), `examples/garage_trap.json` (trap, wrist grab, release), `examples/courtyard_staff.json` (staff against stage sword, disarm).

**What the engine gets.** The engine moves the head first after a `firm` or `full` blow, names a single blow from the first blow word in `do` and closes a clip of taps as pad work; the builder writes for it (a NOTE each; `_power` keeps the designed power): a single blow on a limb or a held thing plays `light`, so the part hit gives (K-PART); a held thing knocked out of the hand plays as `confront` with its flight in `do` (K-OBJECT); a clip whose blows are all taps plays them light (K-TAP); a Chinese target or hit on the place that would name the blow (手肘 → an elbow, 撞上 → a slam) is said plainly (臂弯, 撞到) (K-NOUN). End a beat of several blows on the head or the body.

**The line between the fighters (K-AXIS).** A card's `setup` is forced on the engine; two shots from set-ups on opposite sides of the line between the fighters swap them on screen (the engine's B-AXIS, B-SIDE). The builder keeps one side: the spec's `line_side`, or the side of the plan that has a set-up for every shot and that more shots want (each forced set-up votes for its side, every other shot for the side the engine picks itself), pinned as `blocking.line_side`. A forced set-up across the line from it, or from the shot before at the cut, is dropped and the engine picks one on the kept side; on a motivated beat (the peak, a fall or a throw, a card that is only `env`, a body driven into the place, a whip round, a move that swings the line round by 45° or more) the builder writes the engine's crossing instead (`blocking.cross`, the 0-based beat index; the side flips after it), one per 15 s. `cross: true` on a card crosses there beyond that, `cross: false` never. Each choice is a NOTE K-AXIS. With no positions or set-ups on the plan the forced set-ups stay as written.

**Fight and acting in one spec.** No second script and no hand merge:
1. `python3 -I scripts/fight_build.py fight.cards.json --acting-stub acting.json` writes `cinedance-acting`'s spec: every beat with the fight's `do`, read and cause, and each person's want.
2. Add the tasks, the lines, the stops (`react`), the tells and the listeners there; `cinedance-acting` builds its Form A (`python3 -I <that skill's folder>/scripts/acting_build.py acting.json --form a --out DIR`). 1.2.6: under `rewrite: "advise"` (the default) that builder writes Form A and prints its rules as `ADVICE`. An `A-TIME` on a `by` the fight timed (the look 0.4 s before a grab, an event inside the first second of a shot, as K-GUARD asks) is one of them: the fight's timing stays, and the two rules do not have to agree. Under `"fix"` they are as shipped, and a fight with grabs and holds does not pass both.
3. `python3 -I scripts/fight_build.py fight.cards.json --acting DIR/<id>.form_a.json --out scene.json` (or `"acting": "<form_a path>"` in the cards). Form A's scene fields win (want, tasks, direction, life), its props join the fight's; card i takes Form A beat i's acting fields (`"acting": j` on a card picks beat j); a card `{"acting": j}` alone places that acting beat in the fight's order (an arrival, the line after the fight). The fight keeps `do`, `by`, `why`, the contact, `power` and `force`. Build `scene.json` with `cinedance-scene`.

## 7. Form B: paragraphs for a hand-written prompt

Head block: `FIGHT —` who fights whom, styles, outcome, one attacker at a time; `CAMERA —` handheld, inside the fight, close on each contact (camera words only here); `DISTANCE —` spots and gaps; `PHYSICS —` "every blow lands with weight at its second; the struck body gives way from the part hit (a blow to the head: the head first, then shoulders, then hips; to an arm or a leg: that limb), the feet stumble a step and plant again; a body driven into a wall or car stops dead on it; every fall stays on the ground". Then per shot:

```
a–b s (2–3 s) · <frame: chest / close / full, over @a's shoulder onto @b> · @a → @b: <the read>. At <t> s <limb, path, target, body behind it> [code], on <part>: <reaction: direction, weight, recovery>. Then <the second event, if any>. Ends: <both positions, the distance>.
```
In the prompt's language; codes stay in your notes; one or two events per shot, the first at its second. Examples: `references/cards-examples.md`.

## 8. Choreography patterns

Pick by the story, never stack them all: **stop-hit** (the straight lands first, the big swing dies halfway); **kick to punch** (a low kick dips the knee, the body pitches into a straight or hook); **trap and hit** (one palm pins the guard, the other hand strikes through); **pressure finish** (straight punches down the centre until a wall or a fall); **two opponents** (the first dropped to screen the second, who steps round and is met); **weapon disarm** (inside the swing, the forearm jams the arm, the weapon on the floor); **grab and release** (the grip, two pulls, a strike or turn opens the hand); **drive into the place** (a grab, a run backwards, a wall, a car or a door stops the body).

## 9. A fight from the user's own reference video

Only the user's own footage: transcribe it as it is (misses and pauses kept), per moment: source and target intervals, who, limb, code or `(no code)`, path, target, contact or miss, reaction, positions; scale the time; build form A or B (`references/cards-reference_video.md`). The result names no person.

## 10. Self-check

- [ ] Every chain resolves with `moves.py resolve`; every blow has limb, path, target, body, a contact second and a matching reaction.
- [ ] Shot 1 is an attack; `power` always set (§4 rule 10); each shot 2–3 s with one or two events, 1–2 contacts, blows 0.6–0.8 s apart, each event inside its window; ten cuts or more per 30 s; one attacker at a time.
- [ ] Spots at the fighting range; each step a move with seconds; sizes by the beat (`close`/`tight` the peak and blows to the head, `chest` body blows and grabs, `full` kicks, falls and hits on the place), 30 % or more `close` or `tight`, one `wide` at most; the angle from the side of the blow, a profile once at most; the spectacle in a shot of its own.
- [ ] The camera handheld and live: no `opener`, no still or locked shot, `regime` handheld; `do` reads as action (the first event at its second, the next "then").
- [ ] Each shot opens on a move: a step, a feint or the read by +0.6 s after its cut (CHECK K-GUARD); after the last fall, throw or hit on the place, a `listen` card close on the one who went down (CHECK K-AFTERFACE).
- [ ] Forced set-ups on one side of the line between the fighters; a crossing only on a motivated beat (NOTE K-AXIS, `cross`); the close hit shots carry `force.on` on the receiver.
- [ ] A fall has the fight law (a beat with `contacts` ≥2); grabs with no blow words (fists, elbows: write forearms, a hand behind, the legs); stage weapons with prop states; adults only; no wounds.
- [ ] Stunt layer (§4b): two hits on the place, one pause, one long struggle over two shots, `fight: "stunt"`.
- [ ] `fight_build.py` exits 0 (with `--acting` when the scene has acting); the spec builds in both languages with exit 0 and none of the codes in §6 left.

## 11. Changes in 1.6.1 (22.11)

- **The line (K-AXIS).** Forced set-ups keep one side of the line between the two fighters: the side is pinned with `blocking.line_side`, an unmotivated set-up across the line is dropped (the engine picks one on the kept side), a motivated crossing (the peak, a fall, a throw, a crash or a drive into the place, a whip round) is written as `blocking.cross`, one per 15 s; card field `cross` (true / false). Cards with no `setup` build as in 1.6.0.
- **A fall into the place (K-ENV).** A card with only `env` and no `type` builds as `confront` (1.6.0: a hit beat with no blow, FIX K-CONTACTS); a fall, a throw or a body driven into a named thing of the place counts as a hit on the place.
- **The face that takes the blow.** `force.on` = the receiver on the peak and on `close` and `tight` hit shots (only where every counted blow is the attacker's; not in pad work). A `chest` hit gets no `force.on`: scene engine 2.4.2 frames the receiver there itself unless the neighbouring shot already holds that face (a forced `on` beside a grab of the same fighter gave B-REPEAT and B-SAMESETUP). Scene engine 2.4.2 reads `force.on`; an older engine prints it as an unknown field (CHECK F-SCHEMA) and frames the striker.
- Old cards keep their format; the new fields are optional. The worked examples were rebuilt: their specs gain `force.on`, and `dock_fight` gains `blocking.line_side` (its last card forces set-up B). Tests: `tests/test_axis_env_on_22_11.py`.

## 12. Changes in 1.6.2 (22.11)

Facts from renders (22.11): fights built by this skill with scene engine 2.4.2 lost 0:2 to a plain 77-word prompt in two of three rounds; the judges: everything plays at medium and wide, the face after the fall is not shown close, guards stand still 1–2 s at the start of shots, the jaw blow is hidden or smeared. Measured face height (share of the frame height, median per shot): the engine's `chest` 0.15–0.18, the peak at `close` 0.10–0.18, a final `listen` card close on the receiver 0.28–0.33, the plain prompt's last close-up 0.59.
- **A blow to the head plays `close`** by default (1.6.1: `chest`), with `force.on` the receiver; body blows and grabs stay `chest`, blows low on the body `medium`, kicks, throws and hits on the place `full`; a card's `frame` or `force.size` wins.
- **K-SIZE counts `close` and `tight` only** (1.6.1: `chest`, `close`, `tight`, `insert`).
- **CHECK K-AFTERFACE** and **CHECK K-GUARD** (§6): advice lines, exit 0.
- **`close_word`**: the built spec carries `"close_word": "texie"` (scene engine 2.4.3 writes `close` as 特写); the cards' own value ("texie" or "jinjing") passes through, another value stops the build.
- The worked examples: each gained a 2 s `listen` card close on the one who fell (`dur` +2 s); `dock_fight`'s last card `medium` → `close`, `courtyard_staff`'s disarm (card 3) `chest` → `close`. Tests: `tests/test_sizes_1_6_2_22_11.py`.
- The builder does not reorder shots: a `close` blow to the head followed by a grab of the same person puts two face shots in a row on that person (in 1.6.1 a forced `on` on such a pair gave the engine's B-REPEAT and B-SAMESETUP, §11).
