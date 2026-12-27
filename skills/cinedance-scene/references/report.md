# Reading the build report

Read this when a build prints something you need to act on. Every build prints the same report, in this order:

1. **The header:** the id, the mode (`scene`, `face`, `pass`), the language, the aspect, the seconds (and why), the camera regime, the register, the genre, the glass, the seed and the engine version.
2. **The shot table:** one row per shot: seconds, beat type, who, set-up, angle, size, view, height, move, third (`L`, `R`; `C` for a shot centred on request) and what holds the other side of the frame (the plan's choices; 2.4.0: the prompt prints the third and the side only with `frame_words: "full"`). `*` marks a shot kept from the previous build.
3. **What changed** against the previous version (a rebuild): the shots and the prompt blocks.
4. **FIX BEFORE DELIVERING:** ERROR, every QUESTION, every ASSET, the inventory line, every CHECK. Nothing is cut from this list.
5. **NOTES:** what the script did by itself.
6. The prompt's length and md5 (for the echo check after pasting), the files written, and the time.

## Exit codes

| Exit | Meaning | What you do |
|---|---|---|
| 0 | a prompt is written | read FIX BEFORE DELIVERING, then deliver |
| 2 | the spec or bible cannot be read or breaks the schema | fix the field at the printed path |
| 3 | blocked: errors remain after the build's own fixes | `<id>.blocked.prompt.txt` holds each error with the field to change above the prompt as built; change the field and build again. An unfilled template slot (L01) is exit 3 with no blocked file: tell the user it is an engine fault and give them the spec and the report |
| 4 | the engine stopped on an error; no prompt | tell the user it is an engine fault and give them the spec and the report |

`film build` exits 3 when any part is blocked; a blocked part prints `BLOCKED` with its errors, and its end state is never carried into the next part.

## KEPT AS WRITTEN

With `rewrite: "advise"` (the default) the report opens with this block, above FIX BEFORE DELIVERING. Each `ADVICE <code> <where>: "as written" → "what the engine would have written"` names a place where the engine left the spec's words or a forced choice alone: a text rewrite (the F- codes of "Rewrites the script made"), the wide rule against a `force` (F-WIDE), or a rule of the acting builder (`ADVICE A-… acting <field>: the rule's message`). Nothing here blocks delivery. The user's words and choices stay; your own filler you may change. `rewrite: "fix"` applies them all as the shipped engine does.

**CAMERA WORDS** (pass mode, right under the block): how many camera nouns of a hand-written brief were written as the view (机位 → 视点, 摄影机 → 画面, "toward the lens" → "toward the frame"). The meaning is the same; the user's design is untouched. `"keep": ["F-DRAW"]` in the spec leaves the camera nouns as written.

## FIX BEFORE DELIVERING

- **ERROR** (exit 3): a contradiction inside the spec. Change the field it names (`blocking.moves[1]`, `beats[3].do`, …) and build again.
- **QUESTION:** the build needs a fact only the story can give (who says a line, which card for this hour). Answer it from the story when you can; otherwise ask the user exactly that question, in their language, with what the build assumed (`built with: …`).
- **ASSET:** a picture to make before the first take (a character sheet, a prop sheet, a location card, a crowd card). The inventory line says what was assumed made: give the made pictures in `elements` or with `--have FILE`.
- **CHECK:** advice. Fix it in the spec when it points at a real gap; a CHECK never blocks. A lint fix the build loop could not apply is a CHECK ending "(a fix the build loop could not apply)".
- `contradiction:`, `stale lock:` and `state change` lines: fix them in the spec.

## The codes

### Blocking (B-)

| Code | Kind | Meaning, and what to change |
|---|---|---|
| B-PLAN | error | a start or a move names a spot or mark the plan does not have: add it to the plan or fix the name. As a check: an exit by a spot or mark with no `exit: true` (the person leaves all the same; give that spot or mark `exit: true`) |
| B-GHOST | error / note | a move or turn of someone not in the place at that second; as a note, a partner who is not present was dropped from a shot |
| B-TELEPORT | error | a person jumps place without a move, or a part's written start disagrees with the previous part's end |
| B-TEXT, B-TEXT-T | error / check | `do` sends someone where the moves do not, or at another second: make `do` and `blocking.moves` agree (a pronoun subject is a CHECK). 2.3.2: only the destination's head is read ("the family down the corridor" is the family, "the shoppers by the flower stall" the shoppers); "steps" after a word that is not its subject is the noun ("the stone steps"); a spot this scene's blocking never uses is passed over for this scene's own places; a passage through a thing the person starts the beat by is no move |
| B-OWNSIDE | error | own-side wording ("on her left") inside the engine's text: tell the user it is an engine fault and give them the spec and the report |
| B-NOSETUP | check | no set-up on the camera side sees a speaker's face: add a set-up behind the partner's shoulder (within 25° of the line to the face) or a turn |
| B-STEPS | check | a step count in `do` the distance does not give |
| B-FAST | check | a move faster than a body goes. A move is a run when its `how` says run, runs, running, sprint, dash or race (or the Chinese for run or dash): up to 6 m/s; any other move is a walk: up to 2 m/s. A move with no `t1` takes the distance at 1.4 m/s. Write "runs" in `how`, give the move more seconds, or move the spot closer |
| B-SAME | check | a move that ends where it starts: give it another `to` or drop it |
| B-DIR | check | one move crosses the screen left-to-right in one shot and right-to-left in another and the re-solve found no pair that keeps one direction: split the move at the cut, force both shots onto set-ups on one side (`force.setup`), or start the move after the cut |
| B-SIDES | check | a `sides` wish the set-ups cannot meet |
| B-FIELD | check | the frame needs someone WHERE puts out of frame and no other choice fits: change the beat's `force` |
| B-ANGLE, B-SEES, B-SIDE, B-VIEW, B-SPEAKER, B-MIDMOVE | check | a forced angle or set-up that the plan says cannot work as written (too far off the line of sight, a back, across the line, a mark out of view, a speaker unseen, a mover placed at the end of the move). The build re-solves its own choices; a CHECK means your `force` keeps it |
| B-CROSS | check | a `cross` beat with no set-up on the far side: dropped; a `cross` beat with no walk through a threshold or visible arc (2.4.2: in a fight clip the peak, a fall, a throw, a crash or a body driven into the place carries its cross); `blocking.cross` given as `true` instead of beat indices (2.4.2: no cross is made; 2.4.1 crashed) |
| B-NOMARK | check | no mark of the plan in view from that set-up: add a mark or move the set-up |
| B-CLOSE | check | two people stand closer than a body allows |
| B-MOVE | check / note | a move that starts before the last one ends; an entrance read from a move |
| B-OPENER | question / check / note | no set-up holds everyone present for the service opener; as a check (only with `opener: true`), a start spot within 0.8 m of the opener's set-up (or behind it): the opener has no room for that person there and the model puts them elsewhere: move the spot, or force another opener set-up (`opener: {"setup": X}`). The message still names the card picture: the opener takes the plan's far three-quarter or `W`, the card's view only when the place has no other set-up (references/spec.md section 12) |
| B-REPEAT | check | two consecutive shots from one set-up on the same face: the model plays the second as the reverse. Give one a `force.setup` or merge the beats |
| B-POSE | check | every person has one posture at every second (stands, sits, kneels, lies, walks): the words give a posture the timeline contradicts ("sits down" for someone already seated all through, "stands up" for someone already on their feet, "sits at the table" while the blocking walks them). Set the posture on the spec (`blocking.start` `pose`, a move's `pose`) or change the words |
| B-THIRD | note / check | the frame geometry: the set-up's own picture puts the face on the other third than the one the shot asked for (the model then tends to centre it). The script prefers a set-up whose picture allows the third, else takes the set-up's third (NOTE); a `force.third` against a forced set-up's picture is a CHECK: force a set-up on that side or drop `force.third` |
| B-AXIS | check | two consecutive shots from set-ups on opposite sides of the line between the two main people (at the cut): they swap sides of the screen and the spec does not ask for it. Force the second shot onto a set-up on the first one's side (the advice names them), or put the beat in `blocking.cross` when the jump is wanted |
| B-SETUP3 | check / note | three or more shots of a clip from one set-up while the place has three or more: the script moves one when another set-up sees the face; what stays is named with its reason (a forced set-up, or no other set-up sees that face on this side of the line: then a note). Force another set-up or angle, or add a set-up to the place |
| B-PROPOSE, B-GAZE | note | a move read from `do` that `blocking.moves` lacks (with the proposed move); a turn added for a gaze named in `do` |
| B-BACKS | note | two people who speak to each other were back to back (more than 60 degrees off each other on the plan), so the script turned one to face the other at the beat's start. To keep a back turned on purpose, write it in that person's `do`: "her back to @x" (also "his"/"their", "back turned to", "back on", "back toward"; the object may be him, her or them for the beat's partner), or give that person their own turn or move in the beat. A seated person is never turned (the head turns) |
| B-CARDVIEW | error / check | a wide from a set-up that breaks the wide rule (it would repeat the card's picture or turn its left-to-right order round). The script re-solves its own choice; when your `force` keeps the set-up, size or angle it is a CHECK: drop that `force` field |
| B-PEAK-THING | check | 2.3.2: the peak beat's `do` or `by` sets a body at a thing of the plan ("her back against the door", "leans on the rail", 背靠着门) that the peak shot's set-up does not see: the frame keeps the face and loses the thing. Force a set-up the message names (`force.setup`), or `keep: ["B-PEAK-THING"]` when the thing is not part of the peak |
| B-FACEBACK | check | a look or a face event falls in a shot that sees that person from behind and no later shot shows the face (or the look comes with a physical action, which never moves): give that second a set-up that sees the face, or a turn |
| B-DENSE | check | 2.4.0: a shot holds three or more events (its lines counted) and the engine found no cut that keeps each event clear of its cut, even moving the later seconds by 0.6 s (F-SHIFT); the advice names the cut and the seconds to move. Write it as two beats of one or two events each, with at least 1 s (1.4 s around a key event or a line; 1.5 s is safe) between the last event of one and the first of the next |
| B-ACTLONG | check | 2.4.0: an action shot (an action register or genre, or a `hit`, `confront` or `chase` beat, a run or a fight) over 3 s: split the beat into beats of 3 s or less, each opening about 1 s before its first event |
| B-CUTS | check | 2.4.0: fewer story cuts than the norm of one per 3 s (`ceil(dur / 3)`, 10 in 30 s; the opener's cut does not count): give more beats of 2–3 s with one or two events each, or at least 1 s between two events (1.4 s around a key event or a line) so the engine can cut between them |
| B-SIZE30 | check | 2.4.0: under 30 % of the story shots are close or tight (2.4.3: chest no longer counts; on renders 中近景 / chest drew a face about 0.22 of the frame height, 中景 / medium 0.20, 近景 / close 0.42), the forced sizes named: give the face beats that should read close `force.size` `close`; a forced medium everywhere fails it. The engine's own choices lean closer by themselves: while under 30 % so far, a medium or full face shot goes to chest (a NOTE B-SIZE30) |
| B-PEAKSIZE | check | 2.4.0: the peak shot is wider than close (forced, when the message says so): the peak plays close or tight (`force.size: "close"`, or drop the forced size). An unforced peak plays close (else tight) by itself when its angle allows it (a NOTE B-PEAKSIZE) |
| B-SAMESETUP | check | 2.4.0: one set-up in two story shots in a row (forced, when the message says so): give the second shot another set-up, or drop its `force.setup` |
| F-SHIFT | note | 2.4.0: a density cut moved the later seconds of a beat (0.6 s at most) so the cut fits ("shot 4: 7.4 s → 7.6 s so a cut fits at 7 s"); `shot_layout: "plan"` never moves a second. To keep a second exact, space the events about 1.5 s apart or give the event its own beat |

### Acting (F- and A-)

| Code | Kind | Meaning, and what to change |
|---|---|---|
| F-TASK | check | a beat with a partner and no task (`by` or `wants`), an act with no second, or a second outside its shot: give one act aimed at `to`, starting "at Ns", inside the beat. 2.4.2: an establishing shot, a blow, a chase and, in a fight clip, a spectacle shot (a fall, a crash, a splash, a hit on the place: every timed clause of its `do` names one, no `by`, no `wants`, no line) ask no task |
| F-TO | check | toward whom? set `to` to someone present in the beat |
| F-LISTEN | check | `listens.who` speaks in the shot, is not present, or is out of the frame (its task is not printed); a listen beat with no `by` and no partner line in its shot; the same listener through the same channel in two `listens` in a row. A `listens` prints only during a partner's line in its own beat; in a beat with no partner line it prints nothing, with no CHECK |
| F-STACK | check | two or more intensity words on a peak: keep the act, drop the words |
| F-WETEYE, F-IRIS | check | wet eyes, tears, light at the eyes: write an act instead (a sob is a sound and a breath, and stays) |
| F-SCAR | check | a scar or wound with no age and size: "an old flat pale line 2 cm long, the same tone as the skin" |
| F-HIDE | check | `hides` with no `leak`: give one timed tell |
| F-SMILE | check | a smile word (smile, grin, smirk; 微笑, 笑容, 咧嘴) in any printed field, the act included: it renders as a grin; write the face event in a close-up ("the outer corners of her eyes crease") or an act of welcome with the hands. A laugh word outside the laugh beat (the beat whose `by`, `leak` or `turn.by` is the laugh). One rule with cinedance-acting (before 21.11: allowed on a beat whose act was a smile) |
| F-RELEASE | check | an effort that ends on the mouth softening: end it on the next act |
| F-FACE | note | a look, a turn or a face event of someone seen from behind was moved to the next shot that sees that face (the note names both seconds). This can change the story order: if it matters, give the beat a set-up that sees the face (`force.setup`, a turn in `blocking`) |
| F-LEAK | check | the timed `leak` falls in a shot that also holds others: split the beat there, or move the leak's second into a shot that holds that person |
| A-WHO, A-LINE | note / question | the actor read from the line; a question when the actor or a line's speaker cannot be read |
| A-RETYPE, A-DUP | note | a listen beat whose person speaks became a talk; `by` repeats `do` (the cue names the target only). 2.3.1: a repeat is an act whose verb `do` writes too ("closes her hand on the handle" beside do's "her hand closes on the handle"; an act on its own subject, "her hands slow on the dough": the verb after the subject, "slow"); an act whose things `do` only names in its other clauses ("tosses the white pigeon" beside "the white pigeon in both hands") prints. Read on the English act when the spec gives one, so both languages decide alike. 2.3.2: the same rule for a `turn`, a `leak` and a `lands` act, which a share of shared things alone dropped from every shot ("at 3s she puts the folded shirt into his hands" beside do's "the folded white shirt in both hands") |
| A-UNREAD | error | 2.3.2: a field of the acting skill (`cinedance-acting`) where this engine reads nothing (before: one more unknown field, CHECK F-SCHEMA, and the acting never reached the prompt). The build stops (exit 3) and names the path this engine reads it at: a beat's `react` → that beat's `by` (the beat's own person, no `by`), `lands` (the partner, no `lands`) or `leak` (anyone else), as `acting_build.py --form a` writes it; a line's `act`, `colour`, `cause`, `shape` → its `how`; a person's `want`, `hides`, `task` as an object (in `people` or the bible) → `want.@x`, `hides.@x`, `tasks.@x`; a `tell` → the `leak` of the beat that holds its second; a beat's `tactic`, `eyes`, `inner` → `tasks.@x`; a task's `want` → its `wants`. Move the field there, or run the acting builder and paste its Form A unchanged. The acting skill's own notes (`pair`, `shot`, a line's `to`) stay CHECK F-SCHEMA; what this engine reads where it stands never blocks (a background person's text `task`, a person's `plays`) |

### The spec, the language, the timing

| Code | Kind | Meaning, and what to change |
|---|---|---|
| F-SCHEMA | check | an unknown field, with the nearest known name, or a value read with a fallback. 2.3.2: a field of the acting skill that this engine reads at another path is ERROR A-UNREAD instead |
| F-LANG | check / note | a field in the other language only, printed as written: give it in the build's language or as `{"en", "zh"}` |
| F-ZH-CHAR | check / note | a rare Chinese character: swapped for the common word, or (a check) none known: write the common word |
| F-SEEN | check | the frame may not show what the beat needs (a speaker's mouth, busy hands, a key act made with the hands or a prop in a chest-up or closer frame, the last image whole): follow the advice or `force` a size |
| F-CUT, F-TIME, F-TIMING | check / note | a cut or an event moved so the events sit inside their shot (F-CUT), a key event too near its cut, beats whose `t` do not sum to `dur` scaled to it, a line moved to fit its speech time, a beat too short for its lines (F-TIMING): give the beat more seconds, split it, or make the beats sum to `dur`. 2.4.2: in a fight shot (`fight_shots`) the key event keeps 1.0 s before its cut (the peak 1.5 s) and the look before the blow 0.3 s after its cut; its CHECK says "cannot sit inside the fight shot" |
| F-DUR | check | a `dur` over 30 s: one generation holds up to 30 s (15 s for a hard beat); built as asked: split it into parts of 30 s or less in a film folder, each part `continues` the one before |
| F-ON | note | 2.4.2: a shot whose frame `force.on` (or the fight default: a close blow frames the one it lands on) turns to another face, so the beat's own person is out of the frame: their act in `by` (the look before the blow) is not printed; `force.on` naming them prints it |
| F-FORCE | check | a `force.setup` the place does not have: the script chose one; use one of the set-ups the message names. 2.4.2: a `force.on` that is not a person of the scene: the shot frames its own person; use one of the tags the message names |
| F-STATE | check | a `by` or `turn.by` changes a prop (unwraps, shuts, hands over, drops, takes off, sets down) and `props.<thing>.states` has no row near that second: add the row, or the lock keeps the old state |
| F-WIDE | note | the wide rule overrode a choice: a forced set-up of a wide was replaced by a high set-up of the rule, or a wide that would repeat the card's view was tightened to chest-up (the note says when it overrode `force.angle`); a `force.size` always stays ("kept"). For a wide, leave the set-up to the script |
| F-LIGHT-HOUR | check | `light.second` is day or evening-sky light on a card whose hour is `night` or `neon`: give the second source the card shows at that hour (references/vocab.md, the daylight-only types) |
| F-ZH-KEY, F-ZH-GRAMMAR | note | a raw bible key replaced by its Chinese label; the script's own Chinese template fills repaired (the fix-level ZL rules) |
| F-SOUND | note | the SOUND line of a shot with no line (the place's live sound, the beat's `sfx`); `keep: ["F-SOUND"]` drops it |
| F-SHOTS | note | the shot count, and the service opener cut in before beat 1 (only with `opener: true`) |
| F-MODE, F-PASS | note | the mode read from the spec; the placement and design lines a pass brief gets |
| F-JOIN | note / check | how a part joins the previous one; a `continues` whose part was not found |
| CENTRED | note | a shot centred and symmetrical on the user's request (`force.third: "centre"`) |
| F-INTENT | check | a beat's `do` (its key nouns and verbs), a line or the ending image is not in the written prompt word for word: an engine rewrite took words (the NOTES name it: a centre word, an own-side position, a simile) or the beat was merged. Rewrite that field so it survives, or `keep` the rewrite's code |
| F-FORM | check | the written prompt misses one of its five parts, prints a line other than twice (the lines part and its shot), holds a centre word in a clip with no centred shot asked, or an old block label: tell the user it is an engine fault and give them the spec and the report |
| F-SQUEEZE | check | fires only when an explicit token `budget` is set (default is unlimited, `"budget": "none"` in `engine_defaults.json`): the full prompt was over that window and the writer tightened it, naming each step that changed the text and where (shots, people, life lines). 2.4.0: repeated body mechanics go first, then blocking and position words; camera and handheld words are cut last. "No story, acting or life word was cut": leave it. When acting and life were shortened (never dropped whole): raise/remove `budget`, split the clip (`continues`), give fewer beats or shorter set-up words, or name it in the delivery note |
| F-BUDGET | check | fires only when an explicit token `budget` is set (default is unlimited): the prompt is over that window at the tightest wording; raise/remove `budget`, split the clip into two generations (`continues`), or give fewer beats, people or props. 2.3.1: a picture row is never cut mid-phrase to fit; a look with no whole first phrase stays whole, and this CHECK says when the prompt is still over |
| F-AGAINST | check | 2.3.1, English builds: a task's `against` reads as a sentence ("the sun is going down", "the young man enjoys holding it"); the English acting prints it as "with … in the way", so write the thing in the way as a noun phrase ("the setting sun and the old man's worry", "the young man's delight in holding it") |
| F-PLACE-THING | check | 2.3.2: a room or a shop named after a thing ("the boot room", "the flower shop", "the wine cellar", 靴子间, 花店, 酒窖: the list is `words.place_thing` in `scripts/lib_lint.json`) stands in the place's own words (its name, map, marks, spots, set-ups, light; the spec's place or the bible's) and the prompt prints it: the model draws the thing (the door "to the boot room" drew boots). Name the place without the thing ("the insulated outer door"); when the thing should be seen, keep the words and add "F-PLACE-THING" to `keep`. The user's own words are never read for it: a line, and a clause of a `do`, an act or the treatment that holds the word, are left out of the prompt before it is searched |
| F-METHOD | check / note | the paragraph acting style keeps acting-method words out of the prompt (want, tactic, task, goal, objective, obstacle, beat, intention; 想, 办法, 任务, 目标, 策略); the ones left come from the spec's own words and are named with their sentence: rewrite those fields as plain behaviour. A CHECK when the spec sets `acting_style: "paragraph"`, a note in the default |
| F-STRANGER | check | a stranger (`kind: "stranger"`) with no `sheet`: with `elements` given and no picture of them in it, they are drawn by words only and kept out of the pictures (the order of the attached pictures holds); to attach one, make the sheet and list the tag in `elements`. With no `elements`, they stay in the pictures: make the sheet before generating |
| F-WRITER | check | the five-part writer stopped and the build carries the block layout instead: tell the user it is an engine fault and give them the spec and the report |
| F-FRAME3 | check | 2.4.0, without `frame_words: "full"`: a face third or a frame side in the prompt ("on the left third", 画面左边) from your own fields (the engine prints none by default): say where the person is in the place ("by the ladder", "at the wheel"), not in the frame; the plan keeps the thirds (set-ups, B-THIRD) |
| F-BLOCKSEC | check | 2.4.0, without `frame_words: "full"`: a person placed at a stop by a second ("at 6 s @x stops at the ladder", 6秒时 @x 停在…) from your own fields: write the act and its cause (`do`, `how`), not where they stop at which second; the blocking keeps the spots |
| F-MECH | check | 2.4.0, without `frame_words: "full"`: the same body-mechanics clause in two or more shots, or in a shot and the closing line: say the mechanics once (the closing line carries the fight and run physics) and keep only each shot's cause, contact and own end state |
| F-SUN | check | 2.4.0, without `frame_words: "full"`: a sun in frame or a backlit look in the prompt (逆光, 日轮, 镜头光斑, backlit, lens flare). The engine never writes it, so it comes from the card's or your own light words: soft light, no sun disc in frame; rewrite the card's light (`light.key.what`) or the field that says it, or make the card again |

### Rewrites the script made (notes)

The script rewrites words that render badly and reports each one: the field, the words before, the words after. Spoken lines and quoted text are never touched; `keep: ["F-…"]` skips a rewrite (not F-CENTRE).

- **F-CENTRE:** centre and symmetry words become the shot's third (only without the centre switch).
- **F-NEG, F-NEG-DROP, F-EYELIGHT:** a negated noun is drawn (F-NEG-DROP: the negated words were dropped; F-EYELIGHT: eye-light words became the matte eye), so a whole negated clause becomes what is seen ("nobody speaks" → "every mouth stays closed"); any other negation stays and becomes a CHECK. A motive (`want`, `wants`, `why`, `hides`, a turn's `cause`, a listener's `wants`) is never rewritten: a negation in it is a CHECK only.
- **F-SHINE, F-EYES, F-GLOW, F-LIGHT, F-LIGHT-…:** shine on a face or a scar becomes matte; eye whites become raised lids and matte irises; ad and spectacle light words become the named source; light words near an eye go.
- **F-SIMILE, F-LITERAL, F-THING, F-STILL, F-LENS-FACE, F-BRACKET, F-CUE, F-DRAW, F-POS:** a simile becomes the thing itself; device and camera nouns become what the frame does (F-DRAW, F-POS: library rows that rewrite a word the model draws badly, or a position phrase); a cue pinned to a quoted word gets its second.
- **F-SCAR, F-DAMAGE, F-HELD, F-LIMBS, F-OWNSIDE:** a scar or bruise becomes an old, sized, matte surface; a held-back tear becomes one timed act; plural limbs on a one-armed person become the one limb; own-side positions become place words or the computed screen side.
- **F-GRAB:** a `hit` beat whose acts name a grab, a hold or a struggle and no blow builds as `confront` (no strikes invented).
- **Choices:** F-SEES, F-CARD, F-ANGLE, F-MOVE, F-FG, F-SIZE, F-VIEW, F-FOCUS, F-PEAK, F-SPLIT, F-COUNT, F-INSERT, F-STICKY, F-PROP, F-PAD, F-WALK, F-ANIMAL, F-ACT, F-LEAK, F-VO, F-ANATOMY (the anatomy line in each shot), SELF-AUDIT (the build's own words rewritten), F-LINT (a fix of the lint loop).

### The lint (L01–L40)

The plan is linted on the engine's full block form before the five-part prompt is written: the lint re-solves a shot that breaks a rule (up to three passes) and blocks on what it cannot fix (exit 3). Its text codes (L-) read that block form, which is not delivered, so they are left out of the report; the written prompt gets F-INTENT, F-FORM, F-BUDGET and L37 of its own. With `--writer classic` every L- code below is reported for the block layout.

| Code | Checks |
|---|---|
| L01–L04 | an unfilled slot; dictionary artefacts; a language leak (Latin words in a Chinese prompt outside tags, lines and headers); the shape of `resolved.json` |
| L05–L08 | grammar junk ("from from", 的的); quotes of `do` in CAMERA and FOCUS; fixers never delete words or touch quotes; Chinese swaps never touch sound words |
| L09–L13 | FIRST FRAME only with a start frame; every tag named in a shot is present; no listener cue on a speaker; no "hands at the sides" for busy hands; "steps in" needs an approach in `do` |
| L14–L19 | gaze targets agree with `do`; along-the-arm names the arm's owner; no person as the soft side of a both-sharp two-shot; a point of view has a viewer and a target; no human words for an animal; voice-over form |
| L20–L24 | the people count equals the present people; a prop "in X's hand" agrees with its state; every named second sits inside its shot; every CHECK can be met by its own advice; every attached picture not made has an ASSET |
| L25–L31 | card words only with an attached card; risky words (film brands, eye light, breath out of the cold, damage in reference texts); weather that fits the place; no person words in a shot with nobody; one height per shot; physics that fits the anatomy; a focus verb that matches `do` |
| L32–L36 | a mark named in a shot is in that set-up's view; every line word for word in the head, inside about 2,000 tokens (over it, the SHOT LIST rows go compact: labels and each shot's key act with its second; a NOTE with each head block's size; past about 3,600 tokens a CHECK: split the clip); the library's own wording; one reference order across a film; a kept shot whose set-up changed is re-solved |
| L37–L39 | L37 (check): a device, crew or production noun outside the lines and quotes: write what the frame shows instead; L38 (check): a silence word in an action, a sound line or the task invites a music score: name the sound that is there; L39 (error): the script's own text runs a tag or a word together (glue): tell the user it is an engine fault and give them the spec and the report |
| L40 | error: a block opens on a lone sentence end ("ACTION — 。", "ACTION — ."): an empty part of the block kept its full stop: tell the user it is an engine fault and give them the spec and the report; nothing to change in your words |

### Chinese grammar (ZL01–ZL35)

A Chinese build runs the Chinese grammar lint of `scripts/lib_zh.json` (doubled units, punctuation debris, measure words, English inside the Chinese, spaces between characters, day words at night, …). Each finding prints its rule id and the words it found. How to act depends on its level:

| Level | Meaning | What you do |
|---|---|---|
| fix (NOTE, F-ZH-GRAMMAR) | the script repaired its own template fill | nothing |
| error | the script's own words break the rule (an engine fault) | tell the user it is an engine fault and give them the spec and the report |
| CHECK, "(written in the spec or bible: rewrite that field)" | the words come from your spec or bible | rewrite that field in plain Chinese, or give it as `{"en", "zh"}` |

The same words are reported once per rule, not once per shot.

### Camera v2 (C-) and speech v2 (S-)

| Code | Kind | Meaning, and what to change |
|---|---|---|
| C-PRESET | check | `force.move` names a move camera v2 does not play as asked: a retired preset or a value outside the camera v2 list ("a retired preset"), or an honoured value whose move this shot cannot carry (nobody travels, nothing rises or falls); the shot is built as the move printed (a live handheld move by default; often `locked` under `camera_style: "plan"`). Use a camera v2 value (references/spec.md, section 8) or write the move in words in `force.move`. `force.move: "locked"` and `force.still: true` give a locked camera with no CHECK |
| C-WINDOW | check | 2.3.2: a set-up a shot uses whose position words put the camera at a window ("at the frosted window", 在小窗边, 窗前): the model reads it as outside, looking in through the glass. Say the room side ("inside the room, by the window, looking in"), or `keep: ["C-WINDOW"]` when the view through the glass is wanted |
| C-CAM | check | the CAMERA line has a retired micro move, two moves, a move triggered by a sound or a line, an orbit past a quarter turn, a push-in on a shot under 3 s (2.4.2: not in a fight shot whose blow, grab or hit on the place carries it), or a rise with nothing rising: one carried move per shot, or a still frame (only on request) |
| C-STILL | check | 2.4.0, the default camera (`camera_style: "live_handheld"`): more than one shot holds a still frame on request (`force.still: true` or `force.move: "locked"`) while every other shot is handheld; a run of still frames reads as a stopped scene. Keep at most one still insert per scene and drop `still` from the others (they go handheld) |
| S-CUT | note | a cut moved so a line starts 1 s after its cut |
| S-TIMING | note / check | a line moved to start 1 s or more after its cut (note); a line under 1 s after its cut or with under 0.7 s of silence after it (check): give the shot more seconds |
| S-ROOM | check | a shot has no room for its line with 1 s of picture before and 0.7 s after: the window was shortened; give the shot more seconds, merge a wordless beat or cut words |
| S-LONG, S-SENTENCES, S-ELLIPSIS, S-DASH | check | a line over 8 words, two or more sentences, an ellipsis, a dash inside: split the line or write the hesitation in `how` (your words are never rewritten) |
| S-DAMP | check | a `how` that names what the voice lacks ("quietly", "flat"): with speech v2 the words were dropped; with speech v1 (the default) the delivery prints as written and the CHECK names the damping words of the cinedance-acting list (quietly, softly, calmly, slowly, coldly, dryly, flatly, evenly, monotone, unhurried, word by word; flat, level, even, low, quiet, soft, calm, slow, cold, dry beside the voice: "in a low voice"; 轻声, 低声, 平静, 缓慢, 慢慢, 冷冷, 干巴巴, 一字一顿 …). Write the speech act + one live colour + the cause or the business |
| S-VOICE | check | volume or pace words in a person's voice. With speech v1 (the default): a damping word ("low", "dry", "calm", "unhurried", "soft") in the voice of anyone in the scene (the bible's, or the spec's `people`), with or without a line here: rewrite it once. A voice is the language and the accent with its markers, the age and at most one timbre phrase |

### CineDance (CD-), 1.2.0

All CHECKs, never blocking (`cd_rules.py`; switch off with `cd_rules: false`).

| Code | What it names | What you do |
|---|---|---|
| CD-STYLE | no style anchor; or in it a vague word (电影感、克制、有质感…), a quality stack (8K…), a specific light source (台灯、夕阳…), a negative (不要…), a clause label unknown or out of order, a line break | ask the user for medium and look (the style gate); rewrite the clause by `cinedance-compiler/references/style-prefix.md` |
| CD-WEAK | a weak position word in the spec's own words, with its field | write contact, a landmark or a rough distance |
| CD-LINE-FIT | a line runs past the clip's end (estimated speaking time) | start it earlier, more seconds, split the clip, or ask about shortening |
| CD-LINE-GAP | under 1 s of quiet before the next line, or an overlap | move the next line later, or ask about shortening |
| CD-LINE-CUT | a line runs past its shot's cut by more than 0.5 s | start it earlier or give its beat more seconds |
| CD-TAG | a person's @tag differs from their own picture's name (`sheet`) | rename the person to the picture's name in the bible and specs |

The tip `CD-STYLE: the style anchor comes from …` reports where the anchor was read and its estimated tokens (plus the window size only when an explicit `budget` is set; default is no token cap). When an explicit `budget` is set, F-SQUEEZE and F-BUDGET measure against it and never cut the anchor or a lens block.

## The files of a build

In `out/` next to the spec unless `--out` is given. A rebuild writes `<id>_v2.*`, `_v3.*`; a build in the language that is not the spec's default (Chinese unless the spec sets `lang`) writes `<id>_zh.*` or `<id>_en.*`.

| File | What |
|---|---|
| `<id>.prompt.txt` | the prompt |
| `<id>.refs.txt` | the pictures to attach, in order, with their roles, and the pictures to make first |
| `<id>.settings.json` | duration, aspect, resolution, cuts, references, the assets needed, checks, the mode, the join, the head's token count, the lint |
| `<id>.resolved.json` | people, the plan used, the camera side, every shot (set-up, angle, size, who is present and seen, the screen order, lines, props, `centre` when centred on request), the end state, the join, fixes, choices, checks |
| `<id>.payload.json`, `.payload.md5` | the exact call body and its md5s |
| `<id>.shots.md` | a plain shot list for the user (`--user-lang` picks its language) |
| `<id>.crowd_edit.txt` | the edit prompt of a crowd card, when one is needed |

## Changes in 2.4.2

Why: the fight skill (1.6.0) writes live, dense, close fights: shots of 2–3 s, a look before each blow (`read`, printed as `by`), a close peak and a fall after it in its own shot. On 2.4.1 the engine still asked 1 s for the look after its cut and 1.5 s for every key event before it (F-CUT on the 2 s shots, cuts moved, the peak stretched to 3 s), framed the peak close-up on the striker's face, and asked a task (`by`) of the fall into the vat (F-TASK). Then the team's poetic shots of hands at work drifted in on a face.

- `fight_shots` (default `"live"`; `--fight-shots live|2.4.1`, `SCENE_FIGHT_SHOTS`, `engine_defaults.json`). Only in a fight clip (`fight`, an action register or genre); every other scene builds as in 2.4.1.
  - Cut margins of a fight shot (a `hit`, `confront` or `chase` beat, or one with a blow or a grab): the key event keeps 1.0 s before its cut, only the peak 1.5 s; the look before the blow (`by` at or before the `do`'s first event) sits 0.3 s or more after its cut and is no key event of the peak; the other events stay 1 s inside. A fight shot that still cannot hold its events: CHECK F-CUT "cannot sit inside the fight shot".
  - Whose face (`force.on`, below): a blow at close or tight (the peak) frames the one it lands on, and a blow at chest too unless the shot before or after is a face shot of that same person (two in a row play as a reverse, B-REPEAT). Such a shot's fight line still names the striker first, and the striker's effort face is not printed; a striker out of the frame loses the look before the blow (`by`), with a NOTE F-ON.
  - A spectacle shot (a fall, a crash, a splash, a hit on the place: every timed clause of its `do` names one, no `by`, no `wants`, no line) asks no task: no CHECK F-TASK.
  - `"2.4.1"`: the 2.4.1 prompt and report byte for byte (an explicit `force.on` still applies). Back to 2.4.1 in full: `fight_shots: "2.4.1"` and `insert_move: "inserts"`.
- `force.on` (`"@tag"`, on a beat's `force`): whose face the shot frames, at any size, in any scene; the beat's own person becomes the partner; the set-up, the angle and the checks follow that face. A tag that is no person of the scene: CHECK F-FORCE, and the shot frames its own person.
- `insert_move` `"hands"` (the default) also covers shots of hands at work, not only inserts: an unmoved shot whose own act inside its seconds is a hand or prop act (the `do`'s timed clauses, `by`, `lands`, `leak`, or its key act), with no line, no face act and no look in its `do`, never drifts in on a face. `poetic_handheld`: 画面一直没有停住，随着呼吸往下漂到手上，贴近{thing} when the act names the beat's thing, else …找到手上在做的事, and no sharpness wandering from a face; `live_handheld`: the face fill and the held reaction of a `listen` / `hold` beat chase the hands (手持，追着手上的动作). Before: the rally spec in poetic, shot 9 (at 21.0 s @tomas yanks the jack handle) printed «…慢慢漂近 @tomas 的脸». `insert_move: "inserts"` (new, `--insert-move inserts`): the 2.4.1 rule, byte for byte; `"face"` still the 2.4.0 words.
- Crossing the line in a fight (`blocking.cross`): a cross on the peak, a fall, a throw, a crash or a body driven into the place needs no walk (before: CHECK B-CROSS "no move through a threshold or a visible arc"). `blocking.cross: true` (no beat index) is a CHECK B-CROSS and makes no cross (before: TypeError, exit 4).
- C-CAM: in a fight shot a blow, a grab or a hit on the place carries a push-in on a shot under 3 s (before: "a push-in with no carrier … lock it").
- Review fixes inside these rules: a look or a face act in the same act wins over its hands (the face drift stays); an animal never drifts "to the hands"; a frame turned by `force.on` keeps the face drift and prints no animal or effort cue of the beat's own person; `force.on` must name someone of the scene (`cast` or `extras`); the look before the blow is a look (eyes, a glance), never the blow itself; a face that "falls" is no spectacle.
- On the regression corpus (9 specs, zh and en; its fight spec is the team's round 3, with 4–5 s beats and forced medium shots) every prompt and every report is unchanged but for the engine version. The fight skill 1.6.0's tannery build (6 shots of 2–3 s) keeps its cuts at 3, 6, 8, 10, 13 s (2.4.1: 2, 5, 8, 10, 13, with F-CUT on shot 4), frames the peak close-up on @hamid, and loses F-TASK on the fall.
- Regression test: `scripts/tests/test_engine_2_4_2_fight.py`.

## Changes in 2.4.1

Why: in a render of the team, an insert of hands at a bolt carried "the frame never settles: it drifts slowly in on X's face" (`poetic_handheld`), and the model drew a face drifting through the shot of hands. Neither `force.move` nor `force.still` removed it.

- `insert_move` (default `"hands"`; `--insert-move hands|face`, `SCENE_INSERT_MOVE`, `engine_defaults.json`): an insert, a top-down detail or a point of view never drifts in on a face. `live_handheld`: an insert is never the held reaction (before: a `listen` / `hold` beat framed as an insert in close-up got "handheld, drifting slowly in on X's face"); it chases what the hands do. `poetic_handheld`: an unmoved insert drifts down to the hands (a detail beat of a person, or no thing named; 画面一直没有停住，随着呼吸往下漂到手上，找到手上在做的事) or hovers close over the thing it frames (随着呼吸贴近…); a point of view breathes with the act (画面一直没有停住，随着呼吸起伏); the sharpness never wanders from a face in an insert.
- `"face"` keeps the 2.4.0 words: with it every build equals 2.4.0 byte for byte.
- Regression test: `scripts/tests/test_engine_2_4_1_insert.py`.

## Changes in 2.4.0

Why: the video examples looked better without the skill; the engine favoured readability over spectacle. Each change is a default with a switch back: `camera_style: "plan"`, `frame_words: "full"` and `shot_layout: "plan"` together give the 2.3.2 prompts byte for byte.

- The camera (`camera_style`, default `"live_handheld"`): every shot handheld and alive; every motivated move kept; inserts, points of view, wides, high set-ups, the opener (when asked for) and the held reaction get a live handheld move instead of a locked frame; a still frame only on request (`force.still: true`, `force.move: "locked"`), CHECK C-STILL for more than one. `"plan"`: the 2.3.2 camera; `"poetic_handheld"` unchanged. The `static` and `smooth` regimes and the classic writer keep theirs; the closing line stays "handheld on the shoulder … to the last frame". The 2.3.2 move budget never limited any build.
- Frame words (`frame_words`, default `"plain"`; `--frame-words full|plain`, `SCENE_FRAME_WORDS`, `engine_defaults.json`): no face third, no frame side, nobody placed by a second; your own `do`, lines and acts print with their seconds; the general body mechanics of a hit once, in the closing line; the engine writes no sun disc, flare or backlit look (the classic writer's LIGHT line puts a sun ahead beyond the frame edge). CHECKs F-FRAME3, F-BLOCKSEC, F-MECH, F-SUN. `"full"`: the 2.3.2 text.
- The shot layout (`shot_layout`, default `"live"`): one or two events per shot, an action shot 3 s at most, one story cut per 3 s or more, the spectacular moment in its own shot, 30 % or more close or tight (2.4.3; chest no longer counts), the peak close or tight, never one set-up twice in a row. CHECKs B-DENSE, B-ACTLONG, B-CUTS, B-SIZE30, B-PEAKSIZE, B-SAMESETUP. `"plan"`: the 2.3.2 layout.
- The squeeze (`squeeze_ladder`, default `"camera_last"`; `"plan"`: the 2.3.2 order): the repeated body mechanics go first, then the blocking and position words; the camera and handheld words are cut last (F-SQUEEZE names every cut).
- The service opener is still off by default and is turned on only on the user's explicit request.
- Regression tests: `scripts/tests/test_engine_2_4_0_camera.py`, `test_engine_2_4_0_frame_words.py`, `test_engine_2_4_0_layout.py`, `test_engine_2_4_0_sizes.py` (each with `python3 -I`).

## Changes in 2.3.2

- ERROR A-UNREAD: a field of the acting skill where this engine reads nothing (a beat's `react` pasted from the acting skill's compact spec, a line's `colour`, a person's `want` in `people`) stops the build (exit 3) and names the path this engine reads it at; before, it was a CHECK F-SCHEMA and the acting was dropped (the QUAY A/B: the reaction "her hands stop on the rope on the word 'sold'" never reached the prompt). Every other unknown field stays CHECK F-SCHEMA.
- CHECK F-PLACE-THING: a room or a shop named after a thing ("the boot room", 靴子间, "the flower shop") in the place's own words, printed in the prompt, is drawn as that thing (the RADIO A/B: the door "to the boot room" drew boots). Name the place without the thing, or `keep` it.
- A line with no `how` is said plainly toward the partner ("says it to @x", 对着 @x 说; with no partner, "says"): the type defaults that damped the voice ("quietly and level", 低声而平稳地, "dry and flat", 干巴巴、语调平平地, "low and hard, each word placed", "softly", "under the breath") are gone; `walk_talk`, `hit`, `chase` and `establish` keep theirs.
- B-TEXT reads the destination's head only, "steps" as a noun after another word, and this scene's own places; no more blocks on "the stone steps", "the shoppers by the flower stall", "the family down the corridor", "toward the open desert".
- A prop state row's look and place may be `["en", "zh"]`, as the acting skill's compact spec writes it (read as `{"en", "zh"}`, a NOTE); before, exit 2.
- CHECK B-PEAK-THING (the peak's body at a thing its set-up does not see) and CHECK C-WINDOW (a set-up at a window reads as outside).
- A `turn`, `leak` or `lands` act is a repeat of `do` only when `do` writes its verb too (the 2.3.1 rule of `by`); before, the shared things alone dropped it from every shot.
- The location card plan in `place` (cinedance-location, `card_build.py --plan`): its `line_side` is read as `blocking.line_side` when the spec gives none (a NOTE; both given and different: the spec's wins, a CHECK F-SCHEMA names both); its `action_line` is kept as a note (the engine draws the line between the two main people itself). Before, both were CHECK F-SCHEMA, read by nothing.
- A Chinese build of a place plan written in English only: one NOTE (F-LANG, a tip) lists the place fields printed in English; before, one CHECK per field and per block (17 lines on the steamer passage plan). The user's own fields (`do`, the acts, a thing, a person) keep their F-LANG CHECK.
- The service opener's documentation follows the code: the plan's far three-quarter set-up, else the high wide `W`, the card's view only when the place has no other set-up (references/spec.md sections 8 and 12, B-OPENER); SKILL.md says when to turn it on.
- Regression tests: `scripts/tests/test_engine_2_3_2.py` (`python3 -I scripts/tests/test_engine_2_3_2.py`).
- 21.11, one rule with cinedance-acting: CHECK F-SMILE flags a smile word in any printed field, the act included (before: allowed on a beat whose act was a smile), and a laugh word outside the laugh beat; a `feel` with a smile word never prints. CHECK F-SMILE also reads each person's `want`, `hides` and task, the `direction`, the last frame, a beat's `end` and a line's `how`. CHECK S-DAMP now also runs with speech v1 (the default) on every delivery (`how`) of a scene or face build, on the side the build prints, with the acting skill's list (an adjective counts where it is the voice: right after the speech act, as a segment of its own, or beside a voice noun). The voice rule, the line length (2–8 words) and the damping list in SKILL.md follow the acting skill. The stunt fight camera line says "each cut comes after an impact, on the stumble" (before: "on an impact"), as the key event keeps 1.5 s before its cut and cinedance-fight cuts on the stumble. Prompts change only where these words are.

## Changes in 2.3.1

- An act (`by`) is dropped as a repeat of `do` (A-DUP), or joined to `do`'s sentence at the same second, only when `do` writes its verb too (in any form; an act on its own subject: the verb after the subject), read on the English act in both languages; before, the act's things named in `do`'s other clauses were enough, and the act vanished from its shot ("at 12.2s tosses the white pigeon …" beside "@rustam stands …, the white pigeon in both hands"; "at 5s raises the white pigeon to his cheek" in the English build only).
- The squeeze step that shortens the picture rows keeps the look's first whole phrase: a comma inside a run of adjectives is not a break ("a short, stocky, very strong young man of about twenty", never "a short"); one word after its article is read as an adjective unless it is a noun of a person ("a woman", "a teenager", "a fisherman"). A look with no whole first phrase stays whole; still over the window, CHECK F-BUDGET.
- CHECK F-AGAINST (English builds): a task's `against` written as a sentence; it prints as "with … in the way" and takes a noun phrase.
- Regression tests: `scripts/tests/test_engine_2_3_1.py` (`python3 -I scripts/tests/test_engine_2_3_1.py`).

## Changes in 2.3.0

- One posture per person at every second: the opener prints the start posture ("stands" when none is given), a settle verb ("sits down") only where the posture changes and once when `do` already says it, a chair edged closer while seated is a seated slide ("still seated", no walking follow); CHECK B-POSE.
- Lines in another language written in Latin letters (`speech` "Dari", "Pashto", "Persian", "Arabic", "Urdu", "Hindi", "Turkish"; optional `accent`): one language line in the prompt; a line's `gloss` goes to the shot list and `<id>.lines.srt`, never to the prompt; transcribed lines are timed like English words.
- The frame geometry (`geometry`, `--geometry on|off`): only people inside a shot's own frame (its size widened a little, the depth the frame looks into, the people its action names) are named soft at its sides; the face's third follows the set-up's picture (B-THIRD); B-AXIS; at most two shots of a clip per set-up when the place has three or more (B-SETUP3).
- `acting_style: "paragraph"`, the default (one plain paragraph per person, each recapping only the events whose subject they are; F-METHOD); `"tasks"` keeps the task lines; `camera_style: "poetic_handheld"`.
- Wrestling (`fight: "wrestle"`, or every contact a grip or a throw): grips, pulls and throws, never a blow; the throw's own reaction; the grappling camera and closing lines. A posture reached by a fall or a throw reads as a fall ("falls flat on her back", 仰面倒在), never "lies down". A body part's owner is said once ("the back of @daud's heel", @daud 的脚跟后面). An act that opens on a place and then another person keeps that person as its subject.
