# The stunt layer: screen fights with weight, travel and a camera inside them

A polite fight renders as two people trading techniques in a void: an even rhythm, stand-offs, a clinch that freezes, no weight, an empty place and a camera that watches from the side. The stunt layer is the default design for every fight (not pad work or a drill). It sits on top of the exchange cards of SKILL.md §3 and the render rules of §4; nothing in them is dropped.

## 1. Six rules

| Rule | Design | Where it goes in the spec |
|---|---|---|
| **Environment** | At least two hits on the place in 15 s: a body driven into a wall, a car, a door, a table, a machine, a row of chairs or bins. The thing answers: it shakes, rocks, rattles, tips, skids or falls, and stays where it lands. The fight travels: each burst ends a few metres from where it began. | the hit in `do` ("his back thuds into the brick beside the steel door and the door rattles in its frame"); a fall, a throw or a body driven into a named thing counts with no strike of its own (a card with only `env` builds as `confront`; "stumbles back into the grey van" in a reaction counts too, 1.6.1); spots laid along a path across the plan, each drive a `blocking.moves` item; a prop that moves gets `props.<thing>.states` rows |
| **Rhythm** | Burst, pause, burst, and one long struggle, all in shots of 2–3 s with one or two events each. A burst is one or two shots of 1–2 contacts, 0.6–0.8 s apart; the pause is breath, distance and a face; the struggle is a grab that keeps changing (pull, turn, drive, slam, shove off), told over two shots of the same grip from two sides. | shot lengths 2–3 s (15 s: six shots, such as 3 + 3 + 2 + 2 + 3 + 2; ten cuts or more per 30 s, K-CUTS); `contacts` 1–2 per shot (K-SHOT, K-EVENTS) |
| **Weight and consequence** | Every hit moves the whole body: head, shoulders, hips, then the feet stumble a step or two and plant again. A big hit sends the body into the place. Fatigue grows: the guard sinks, the mouth opens for air, each recovery comes slower. | `contact.end` with the stumble and where it ends ("folded over the ribs against the toppled bins, one hand on a lid"); the pause beat's `do` (chest heaving, pushing up off the car) |
| **Dirty, desperate moves** | Grabs on the collar, the jacket, the back of the neck; shoves; a headlock; a caught kick; a body run backwards and thrown into the place. | a grab card (`grab`, no blow in `do`, `by` or `turn.by`): it builds as `confront`, printed as written, with the grip's weight. Write "thuds into", "drives him back", "pushes against", never "slams", "shoves" or "strikes" inside a grab beat |
| **The camera inside the fight** | A handheld in every shot that rides behind the attacker's shoulder and is knocked by each blow; never a still or locked shot, never the engine's opener. The contact from the side of the blow, close on the face that takes the big hit (`force.on`, the receiver, written by the builder from 1.6.1); the camera keeps one side of the line between the fighters and crosses it only on the big hit, a fall or a whip round (`blocking.cross`, K-AXIS); the cut comes after the impact, on the stumble, and the next shot catches the struck body still moving; the fall or crash after the big hit in a shot of its own; one full shot that shows the travel, feet and floor in frame. | top level `fight: "stunt"` (the engine's stunt lines, §3) and `regime: "handheld"` (the builder writes it); `force.size` by the beat (`close` for the peak and blows to the head, `chest` for body blows and grabs, `full` for the travel, the fall and a hit on the place; after the last fall a `listen` card close on the one who fell, CHECK K-AFTERFACE, 1.6.2); the angle `ots` from the side of the blow, a profile once at most; the big contact at +1.0 to +1.5 s of a 3 s shot, at least 1.5 s before the cut (K-CAMERA, K-SIZE, K-ANGLE, K-PEAK) |
| **Character** | The style says who they are: the heavy one walks through punches and grabs; the quick one slips, angles off and makes him pay; the calm one uses their force; the big brawler reaches and swings over the top; the kicker keeps the distance until the leg is caught. | `want`, `by`, `why` and the verbs of `do`; one style per fighter, never the same move twice in a row from both |

## 2. The 15 s template

Six shots, five cuts (ten per 30 s); no opener; handheld in every shot.

| Shot | Length | Content | Size, angle |
|---|---|---|---|
| 1 burst | 3 s | the fight is already on: 2 contacts, the first at +1.0 s, the second 0.6–0.8 s later; the receiver is moved a step and keeps coming (character) | `chest` for hands (`full` for kicks), over the attacker's shoulder |
| 2 struggle, grip | 3 s | a lunge and the grip at +1.0 s, the drive begins (one or two events) | `chest`, over the shoulder of the one who grabs |
| 3 struggle, hit on the place | 2 s | the same grip from the other side: the drive of 2–4 m ends in a slam into a wall, a door, the bins at +1.0 s; the thing shakes or falls | `full` (from a high or side set-up in a narrow place) |
| 4 pause | 2 s | `type: "listen"` on the struck one: chest heaving, pushing up off the thing they hit, the eyes find the other, the jaw sets | `close` |
| 5 big hit | 3 s | the biggest hit at +1.0 to +1.5 s (`power: "full"`, `peak: true`); the cut comes on the stumble | `close` or `tight` on the face that takes it |
| 6 the fall | 2 s | the fall or the crash the big hit causes, at +1.0 s (`env`), ending on the last image | `full` |

Swap the order when the story needs it (the big hit and its fall first, then the struggle; the pause in front of the struggle when a third person enters). Keep one pause, one long struggle over two shots and the fall in its own shot in every fight.

## 3. What `fight: "stunt"` prints

With the stunt variant of the engine, a spec with top level `fight: "stunt"` swaps four standard lines (any other spec builds as before):
- the fight camera line in FORMAT: the frame inside the fight, close behind the attacker's shoulder, knocked by each blow; each cut after an impact, on the stumble, the next shot picking up the struck body still moving (the engine's words; the lint still keeps a big contact at least 1.5 s before the cut, so the cut lands on the stumble; `regime: "handheld"`, written by the builder, keeps every shot handheld);
- the body's support clause in each contact: the feet stumble a step or two with the force and plant again;
- the PHYSICS hits line: whole-body give, bodies stopped dead on walls, cars, machines and doors, loose things falling and staying, growing fatigue;
- the fight law: bursts and pauses, travel into the place, close and dirty (clothes and the back of the neck, shoves, a headlock, a body thrown off its feet).

An engine without the stunt lines builds the same spec with its standard lines; nothing breaks.

## 4. Build notes

- **Full frames in narrow places.** A corridor or an alley may have no set-up far enough for a `full` shot (CHECK B-CARDVIEW). Force `"setup": "W"` (the high set-up the script builds) with `"angle": "walk_side"` or `"high_down"` for the travel shot (one `wide` at most); for a kick, force a side set-up with `"angle": "three_quarter"`. A B-CARDVIEW that stays after that is a geometry warning, not a story fault: name it in the delivery note.
- **Moves.** A drive of 3 m in under 1.5 s is B-FAST: start it earlier or say "dashes" in `how`.
- **Chinese counts.** The lint counts one blow per clause by 出拳, 挥拳, 一拳, 踢, 撞向, 砸向, 肘击: write 前手出拳，一记直拳 rather than 一记直拳 alone, and keep 这一拳 out of a clause (it reads as "one punch" and caps the count at 1).
- **Common characters.** Write 跌撞 (not 踉跄), 脚下轻快 (not 踮着脚), 猛推 (not 推搡).
- **Safety.** Adults only, stage combat, no blood or wounds: the result lives in posture, breath and the place that was hit.
