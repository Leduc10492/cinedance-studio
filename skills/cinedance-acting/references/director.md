---
name: cinedance-acting
description: "Directs the acting of AI video scenes (Seedance 2.5 and similar) so faces, bodies and voices read on screen: face, eyes, blinks, voice and laughter. Each person gets a want toward the partner and a business for the hands; every act lands at its second with its cause; a reaction breaks the work off and the body answers (a held stop only in a quiet scene); the peak plays close; listeners react out of step. Each line gets a speech act, one live vocal colour and a shape of the voice; a laugh the scene asks for is a ladder. A script builds the text and blocks feeling labels, stock faces, smile words, unison reactions, damping words, method words, face events outside a face shot, events at a cut, a peak in a medium. Use for any video prompt with people who talk, listen, react or laugh, and when acting looks dead, wooden, grinning, over-blinking or over-acted, or lines sound flat. RU: актёрская игра, мёртвое лицо, эмоции, мимика, голос, подача реплик, смех. Not for stills, character sheets or fight blocking."
metadata:
  version: "2.1.0"
---

# cinedance-acting

The video model plays what it reads as a **physical act at a second, inside a frame that shows it**. A feeling written as a word ("sad", "shocked", "menacing") plays as theatre, a caricature or a dead face. So every person plays a task, not a feeling:
- **one act aimed at the partner, at its second, with its cause** in parentheses;
- **a reaction that breaks the work off:** the work stops, the body answers at once, then a decision; the held half-second stop belongs to a quiet scene only (§3);
- **a hidden fact as one tell** at its second that holds;
- **hands that are busy the whole scene** with a thing or a touch;
- **each line as a speech act with one live colour and one shape of the voice**;
- a face event only where the face is seen; one peak.

Truth and specifics, sized in centimetres and half-seconds. Where the moment is big, the whole body plays it: a blank, held-back face reads as dead. The faces are seen close: the peak in a close-up, three shots in ten or more chest-up or closer (§4). The camera is the scene engine's, handheld and alive by default; the acting never asks the frame to hold.

## 1. Intake

Settle from the brief, the shots and the pictures:
1. **The event:** what has changed between the first and the last frame; what happened just before.
2. **Per person, the task** (§2).
3. **The lines** word for word, with speaker and addressee; whether the brief has a **laugh** (§8).
4. **The shots:** each size and who is seen from the front, side or back. Without a shot list, choose the frames §3 needs.
5. **Casting:** the model gives an act to whoever looks the part (the stocky one gets the fight). When the act and the look disagree, say so in one line.
6. **The tone:** live by default (an argument, a chase, a fight, anything loud or fast: reactions full, the body moving); `tone: "quiet"` only for a still scene (a confession at the sink, grief alone, a held threat across a table), where the held stop plays (§3).

Ask **one question at most**, only when a want or a line's speaker is unclear. Otherwise decide, and name your decisions in one line when you deliver. Keep the user's shots, lines, places and references exactly; change only the acting.

- **Acting written inside the user's shot** ("wide: her eyes fill with tears"): keep the shot as written, play the moment with what that frame shows (the hands, the body, the breath), and offer a closer shot in one line.
- **A smile the user asks for:** keep the intent, write it as the face event in a close-up ("the outer corners of her eyes crease", an act of welcome with the hands), and say in one line that the word itself renders as a grin.

## 2. The task, per person

| Field | What it is | Example |
|---|---|---|
| `want` | what they need from the partner in this scene (alone: from the thing or the place) | "to make her pick up the envelope herself" |
| `task.against` | what stands in the way, as a **noun phrase**, never a sentence (not in Form B; the scene engine prints "with … in the way") | "her refusal of him once before" |
| `task.tactic` | how they go after it **with the hands, on a thing or a touch, the whole scene** | "he keeps two fingers on the sealed envelope and lets the letter carry the threat" |
| `task.eyes` | a job for the eyes | "on her face, steady behind his glasses" |
| `task.inner` | one unsaid thought, third person; prints as the cause | "she will open it the moment he leaves" |
| `hides` + `tell` | a **fact** they keep back, and the one tell that shows it at its second | "that her sister's letters stopped in the autumn"; at 6.6 s "her eyes go down to the envelope and come back to his glasses" |

- Every person with a `want` needs a `task` with `tactic` and `eyes`. It prints as one living paragraph: "@colonel needs to … He keeps … (she will …). @colonel's eyes: …".
- The words of the method (want, tactic, task, beat) stay in the spec. A feeling pair ("courtesy over anger") is a note for you; it is never printed.
- The facade is the business and the posture; the leak is **one** tell that holds. No quarter-second flash of the truth: it does not render.

## 3. Acts, reactions, the turn, the peak

Per beat, for each person in the frame:
- **The act:** a verb aimed at the partner (press, test, stall, plead, warn), carried by the hands, the eyes or the distance, never a route alone ("walks to the door"). **The cause** in parentheses, third person: "(the letter has to reach her hand by her own choice)". A new thought gets a new target for the eyes.
- **A reaction** (`react`: `t`, `cue`, `stops`, `eyes`, `body`, `then`): a concrete cue (a word, a sound); the work breaks off where it is (the glass just below her lips); the eyes go to the cause (adult shock narrows the eyes, it never widens them); then one decision. One reaction per person per beat. How it plays depends on the scene's `tone`:
  - **live** (the default): the body answers at once, no held pause: `body` names how ("her breath catches and she steps back off the sofa"); without `body` the first reaction of the scene prints "the body answers it: the breath, the shoulders, the weight", the later ones "the body answers it" (no body mechanics printed twice). A reaction that holds the body still ("her shoulders go still", "freezes") in a live scene is a NOTE A-TONE. A beat of `type` hit, fight, grab, struggle, confront or chase plays live in any scene.
  - **quiet** (`tone: "quiet"`): the stop: one channel moves, half a second of stillness, "that stop is the whole reaction"; `body` is not printed.
- **A group reacts out of step:** the nearest first, the next about a second later (0.6 s at least), one keeps working.
- **The turn:** the second the tactic changes, its cause, the new act. **Status** moves with it: who sits, holds the prop, closes the distance, looks away first, touches.
- **The peak:** one per scene (the beat marked `peak`, or the beat the user names), after a held moment, nothing stacked on it. The model plays the **first** verb of a peak, so put the act that must play first. The result lands in the partner (`lands`). **The peak plays open (2.1):** full voice ("shouting at full volume"), a lunge, a grab, tears with their path, wet eyes, a sob: the tear and wet-eye rules (A-FACE, A-LIT "bursts into tears") are lifted in the peak beat only; every other beat keeps them.
- **Size and time:** a nod of a centimetre on the word "now", half a second of stillness, an act tied to a word of the line.

**Timing:** named events only, each at its second with its cause; no frequency quotas or filler lists in the prompt. 1–2 events per person per shot, 0.6 s apart or more (a laugh ladder or a tear chain counts as one; a close-up held 5 s or more can carry a third: the stop, a tell, the turn). Place them so that a face on screen for 4–5 s has one. Nothing within **1 s of a cut** (the model drops it); the turn and the peak 1.5 s or more before the cut; the clip's last 1.5 s hold the end state, alive. A beat with a line runs 4 s or more (5 s in the last shot); a clip shorter than that with a line does not build: say so in one line and offer the length.

## 4. Size the acting to the shot

**How close (2.1).** The before/after renders of 22.11 came out medium shot after medium shot and the side with closer faces read stronger. So:
- **The peak plays a close-up or an extreme close-up** (`force` `{"size": "close" | "tight", "angle": a face angle}`). A peak with no size anywhere gets `"size": "close"` in Form A, with the angle given in `force` or the `shot` heading, else three-quarter (NOTE A-SIZE; never on a fight beat, whose frame is the fight skill's); a close size with no angle gets the angle of its `shot` heading, else three-quarter (NOTE). A peak made with the hands brings the hand up into the face's frame ("the phone rising into the frame"), or plays its hand act in the beat before. A medium at the peak is a FIX A-SIZE, unless it is the director's frame (a size forced with no angle: NOTE).
- **30 % of the shots or more are chest-up or closer** in a scene of 3 shots or more (FIX A-CLOSE; a NOTE when the fight skill owns the frames). A shot with no size counts as wider.
- **Never a default medium.** Force a size only where the acting needs it; elsewhere leave the size to the scene engine (`force` with a set-up or an angle and no size).
- **No camera, no layout in the acting:** the camera, its moves, the thirds of the frame and where people stand at a second are the scene engine's (handheld and alive by default there). The acting never writes "the camera", "hold the frame", "a third of the frame" (NOTE A-EDGE).

| Shot | Carries |
|---|---|
| wide, full | the body, the act, the business, the distance |
| medium | + head, shoulders, hands, where the eyes are held ("his eyes on the boy"); hand acts; lines |
| chest-up | + **eye events**, timed changes: the eyes drop, come back, close; brows, lids, a blink, a swallow, the breath |
| close-up | + the mouth, lips, jaw, chin, an upward look; the turn and the peak on the face; tears, the laugh ladder (a shout reads from a medium) |
| insert | the hand and the thing |

- **A face event only where the face is seen:** chest-up or closer, front or three-quarter, never on a back. A hand act plays in a frame that holds the hand and the face together: a medium, or a chest-up with the hand raised into it; the face's answer in the next chest-up or close.
- The turn and the peak each get a close-up of the changing face; a turn made with the hands or a prop plays medium or closer, face in view; the peak stays close (above).
- At chest-up the eyes go down or to the side; an upward look shows the whites, so it plays only in a close-up.
- Every look has a target: a person or a thing. Outside the shot, name it and where it is in the place ("her eyes go to @teo at the back door"), never the frame's edge or a side: the scene engine writes the frame and the sides (NOTE A-EDGE).

## 5. The face

- **The eyes lead:** they reach the target a moment before the head turns. The gaze rests on the partner; a look away is an event to a named thing that comes back, or holds to the end of its shot. A gaze parked down for a whole scene reads as a statue.
- **One named blink in the scene**, at a decision: "her eyes close once, slowly, and open on him". Every mention of the word calls blinks: write "blink" once at most; elsewhere "the eyes stay on him".
- **The mouth, lips, jaw and chin** change only in a close-up, one change at a time ("the lips press into a line", "the chin puckers once and steadies"). The held "mouth closed after the last word" ("after his line his mouth closes") is a state that ends the line, not a change: it fits any frame. No millimetres on a mouth corner, no "jaw set".
- **Held-back tears** (every beat but the peak): the chin puckers once and steadies, a swallow, the back of the wrist pressed under one eye. No wet, glassy or shining words at the eyes outside the peak: they render as tears. Tears play in the peak beat only (the open peak, §3): close-up, three-quarter, the face held 6–10 s, the tear with its path; the sob in the sound line or the peak's acts.
- **No smile words** (smile, grin, smirk): they render as grins. Warmth shows through an act on a thing and a held face; a laugh the brief asks for is the ladder (§8).
- **The head** moves a little with the breath; listening, it tips a few degrees toward the speaker. Big head moves only as events.
- **Light and wet words stay off the eyes** (glint, glow, sparkle, catch lights, the whites): glowing eyes. Put the light on a thing of the place.

Full lists by channel, with frames: `references/vocabulary.md`.

## 6. Hands and business

- The hands are busy the whole scene with a thing or a touch: a glass turned, notes counted, a towel twisted. The business carries the subtext (eating through the break-up, buttoning his coat instead of asking him to stay).
- It runs under the lines and **stops or goes wrong** on the key moment, with a visible result: "her hands stop in the suds and the plate sinks under the water".
- Every prop act the scene depends on needs a frame that shows it and a prop state at its second (`props.<thing>.states`).
- The body plays in every beat (a lean, a step, a touch). No gesture frozen for more than ~3 s. A bare open palm held out at the partner reads as a demand. Hair and cloth move only with a driver.

## 7. Lines and the voice

- **The lines head the prompt** word for word, with speaker, addressee and seconds (`LINES`), with no delivery there.
- **The delivery prints once, in the shot, right before the line:** a speech act + **one live colour** + the cause or the business + **one vocal shape**, at most 14 words: "admits it wearily to her back, the last word dropping".
  - Live colours: **warmly, sharply, wearily, briskly, urgently, nervously**. Flat: lightly, gently, plainly. Smile-drawing: brightly, cheerfully, teasingly.
  - **Damping words** flatten the voice in a delivery and in a voice line: flat, level, even, monotone, low, quiet, soft, calm, slow, slowly, cold, dry, unhurried, word by word. Restraint is written as held movement: "the voice cracking on 'home'". Volume when needed: "shouting at full volume", "barely above a whisper".
- **The drawing of the voice across the scene:** the pitch moves from line to line, never the same shape twice in a row for one speaker; at most **one** line in the scene, the one that costs its speaker most, cracks on one named word; the default shape is the last word dropping. One shape per line, never a pitch plan in a separate block (NOTE A-VOICE). Shapes: the last word dropping, rising on the last word, the voice cracking on 'X', leaning hard on 'X', the breath catching before it, a fraction too fast, trailing off, wavering on 'X', the last word cut off.
- **A voice line** (a bible `voice`) names the language and the accent with its markers ("English with a General American accent, hard R's, open vowels"), the age, at most one timbre phrase. Text holds the accent well and the timbre weakly; for an exact timbre the user gives an audio reference.
- **Text:** the script's lines stay word for word; a long one may split at its sentence ends into consecutive lines of the same speaker, each with its window. Lines you write: 2–8 words, one sentence (two short at most), spoken grammar, the key word first or last. A break is a dash: "I— I counted." (once a scene). No ellipsis (it is mumbled), no capitals for stress (they shout): stress is the shape "leaning hard on 'sister'".
- **A cut-in** is a real started word: the first line ends on a dash, the cut-in is one or two words ending on a dash, in its own window right after (1 s after in a Form A build); the first speaker visibly hears it. Never two voices at once (A-ROOM).
- **Pauses** are events with a second: before a hard line "half a second before it, her eyes drop to the cup and come back"; a word that will not come: "her lips part and close; the second try makes it out".
- **Room:** a line starts 1 s or more after its cut; window ≥ words ÷ 2.5 + 0.5 s (≥1.5 s; the builder prints it), ~0.7 s clear after, 2 s in the last shot. The speaker medium or closer, front or three-quarter.
- Nothing after a line's closing brace on its line (it gets spoken). The line never names the hidden fact. A question and its answer share a shot or one cut. Speech and laughter never overlap.

## 8. Laughter (only when the brief has a laugh)

A laugh plays in a close-up that sees the face, as a ladder of steps about 0.8 s apart, each step once, never back to an earlier one. Pick 3–6 steps by the size of the laugh:
1. one mouth corner lifts and is pressed back down;
2. the eyes give way first: the lower lids rise, creases at the outer corners, the lips still held;
3. one short laugh of breath through the nose;
4. one loud bark of a laugh, the shoulders jump;
5. laughter on the out-breaths in short voiced bursts, the shoulders shaking, the head dropping forward;
6. the laugh runs out of air: the shoulders still shaking, breathy wheezes, the eyes closed;
7. the exit: a long breath out, the back of a hand under one eye, the face settles;
8. the eyes meet: one short second wave in both, out of step, then it settles.

Lines come before the laugh or after it. A hand or a prop at the mouth comes 1 s after the face has read, or not at all. A listener catches it a second later, never together. The teller of a joke keeps a straight face to the cut. In the spec: steps 1–2 in `by`, the break (step 4) in `turn.by`, the catch (step 3, the laugh of breath through the nose) in `leak`, the sounds in `sfx`, the exit in `end` or the next beat; laugh words only in that beat.

## 9. Listening

- **Every line gets a reaction from its listener** (the builder checks it, A-LISTEN); **each key line gets the listener's own shot** (or a set-up that sees their face), the reaction starting on the speaker's key word: "at 27 s his eyes go to her face, his breath stops, he leans back". In 15 s an answer is the reaction.
- One channel per listener per line in a quiet scene; in a live scene the listener's body may answer with two (the eyes and the weight). Vary them shot to shot: the eyes (to the speaker's near eye), touch, the business stopping, the breath with the shoulders, the weight. A listener's move used twice turns into a tic.
- The listener's mouth stays closed. A listener seen from behind gets no face event.

## 10. The scene decides

| Scene | Acts | Peak |
|---|---|---|
| confession | the confessor's business stalls, then stops; the listener's hands stop with a result | acceptance or refusal as an act |
| grief | the daily task goes on until it meets a thing of the one who is gone | the tear with its path, a timed sob in the sound |
| threat | courtesy or work done close to the partner; warm deliveries beside a held face | an intimate touch that is an order |
| love | the touch in a medium that holds both faces and the hands; the faces' answer chest-up or close | the first touch |
| comedy | played straight: set-up, a held second, punch, the reaction in its own shot | the laugh ladder in a close-up (§8) |
| interrogation | the questioner's routine; the suspect's hands, the eyes to the door | the routine stops |
| fight | effort (brows knotted, breath through the nose), worded anew each shot; each blow with its contact | the open mouth |
| grab, struggle | the grip (hand, place, second); two pulls with directions; the weight back; a thing going over; type `confront` | the hand opening, in a medium that frames both hands |
| silent | objects carry the change; a named event when a face has held 4–5 s | the turn in close |

People who cannot act (asleep, dead) get a state line and no listener reaction. An animal acts through its own anatomy. Character sheets stay neutral: the acting lives only in the video.

## 11. What renders badly → what to write

- A feeling label ("sad", "guilty", "scared", "tense", "menacing", "emotional") or a route plus mood → a stock face → the task and its act with a cause.
- Eyes widen, a gasp, the jaw drops, "shocked", "stunned" → theatre → the stop (`react`).
- Smile, grin, laugh, "amused", "teasing" → grins → the act; the laugh ladder only when the brief has a laugh.
- "Everyone turns", "in unison" → a chorus → staggered, one keeps working.
- Wet or shining eyes, "tears she holds back" outside the peak → tears → the chin, a swallow, the wrist under one eye (at the peak they are allowed: the open peak).
- A mouth corner in millimetres, "jaw set", the mouth at chest-up → grimaces → one channel at chest-up, the mouth only in a close-up.
- The word "blink" in every shot → a tic → one named blink in the scene.
- A damping word or a stack of evenness in the voice → a monotone → one colour and one shape.
- A face event in a wide or medium, on a back → nothing reads → a chest-up or close, or the act with the hands.
- An event within 1 s of a cut → dropped → earlier, or in the next shot.
- Negations, similes, quoted first-person thoughts, "as if to …", camera or crew words in acting text → spoken aloud or drawn → what is there, the cause in parentheses, third person.
- Several intensity words on the peak → shouting, bared teeth → one act at its second.
- A medium shot after a medium shot, the peak in a medium → a small, flat scene → the peak in a close-up, 30 % chest-up or closer (§4).
- A held stop in a loud scene ("freezes", "goes still", half a second of stillness) → a dead pause → `tone` live: the body answers (`react.body`).

## 12. Build by script

1. Write the compact spec (shape: `examples/*.json`; a blank one to copy: `examples/template.json`).
2. `python3 -I scripts/acting_build.py scene.json --form b` prints the prompt text (Form B); `--form a` the acting fields for a `cinedance-scene` spec (Form A: when that skill is installed, paste them into its spec and build there); `--lang zh` the Chinese side; `--out DIR` writes files; `--check` prints only the FIXES or `CLEAN`.
3. Exit 2 prints FIXES: change the spec, never the output, and build again until exit 0. NOTE lines are advice and never block.
4. **Form A goes into the scene spec as the builder prints it**, never the compact spec: `react`, `pair`, `say[].act/colour/cause/shape` and `shot` are compact-only fields; the scene engine stops the build on them (ERROR A-UNREAD, exit 3; older engines dropped them with CHECK F-SCHEMA). Its `people` (each person's `voice`) goes into the scene spec's `people` record by record, beside what is there (with a bible, the spec's `voice` wins for this clip). Build, paste, then read every ERROR and CHECK of the scene build, and take its newest build (`<id>_vN`, the highest N).
5. **A fight beat** (`type` `hit`, from `cinedance-fight`): its `do`, `by`, `why` and `force` belong to the fight skill, which keeps them when it merges the acting back; what this builder finds there prints as a NOTE. The acting you add to that beat (`leak`, `lands`, `listens`, `turn`, `say`) is checked as usual.

| Compact spec | Builds |
|---|---|
| `people` {"@a": {`want`, `task` {against, tactic, eyes, inner}, `hides`, `tell` [t, en, zh], `voice`}}, top `direction` | the ACTING paragraph per person; Form A `want`, `tasks`, `hides`, `direction`; the tell as the `leak` of the beat that holds its second |
| beat `who`, `to`, `t` (seconds), `type`, `do`, `by` [t, en, zh], `why` | the shot paragraph: "@a → @b: at 21 s … (why)" |
| beat `react` {who, t, cue, stops, eyes, body, then} | the reaction as a timed act (`by`, the partner's `lands`, or a `leak`): live, the body answers (`body`); quiet, the held stop |
| `turn` {t, cause, by}, `peak`, `key` | the turn; the one peak (`key` = its second) |
| `say` [{who, line, t, act, colour, cause, shape, zh}] | LINES; the delivery before the line in its shot |
| `leak`, `lands`, `listens` {who, by}, `face`, `sfx`, `force` {size, angle}, `shot`, `props` | as named; `shot` is the Form B heading |
| `end` | the shot's closing state: "To the cut: …", in the last shot "The last frame: …" |
| `people.@a.voice` | "@a's voice: …" in ACTING (the language, the accent, the age); Form A `people.@a.voice`, where the scene engine reads it |
| top `id`, `speech` (the language of the lines, "English"), `sound` (the sound bed), `note` (one more ACTING sentence) | Form B head and file names |
| top `tone` ("live", the default, or "quiet"); `react.body` | how a reaction prints (§3); compact-only, Form A never carries `tone` |

- **Language.** Every text is "en" or ["en", "zh"]. The video prompt is in the engine's language, never in the chat's: with the scene skill, Chinese by default (Form A carries both sides; English by its `--lang en`); a Form B prompt, English (`--lang en`, the default) or Chinese (`--lang zh`, both sides in every field; a NOTE lists the fields left English). A Russian or Spanish chat still gets an English or Chinese prompt. The lines stay as the user wrote them, in their own language. Chinese plays timed acts more reliably on Seedance.
- Force the frame on every beat with a face event or the turn: `{"size": "chest" | "close", "angle": "three_quarter" | "ots"}`; the peak `"close"` or `"tight"` with a face angle (the builder fills it when no size is given); a hand or prop beat `"medium"` or `"chest"` with a face angle, or no size at all (the engine picks). On the turn and the peak a right size with no angle gets the heading's angle, else three-quarter (NOTE A-SIZE); a size outside the wanted ones forced with no angle is the director's frame: it stays, with a NOTE.
- Codes, fields, the Chinese side and the traps: `references/form_a.md`. What changed in 2.0 and 2.1 and why: `references/changelog.md`.
- Paste: the head blocks (`LINES`, `ACTING`, `SOUND`, `PROPS`) near the top of the prompt, each shot paragraph under its shot, without the reading wrapper (the intro line, the fence, the `> `). Shots are numbered from 1 and the first starts at 0 s (no service opener; the scene engine has it off by default). The first act of a clip comes 1 s or more after 0 s.
- Without code execution, write Form B by hand in the same shape and run §13 yourself.

## 13. Self-check

- [ ] The lines word for word on top; each person a task and a business for the hands; no feeling word, no method word, no smile word.
- [ ] Each beat: one act at a partner, at a second, with its cause; reactions out of step, live (the body answers) unless the scene is quiet (the held stop); one tell per hidden fact; one peak, its first verb the one that must play.
- [ ] Every face event in a chest-up or closer shot that sees the face; the mouth only close; the peak close or extreme close; 30 % of the shots chest-up or closer; no forced medium the acting does not need; nothing within 1 s of a cut.
- [ ] The tone: live unless the scene is still; in a live scene no held stop, the body answers.
- [ ] Every delivery: one colour, one shape; the shapes vary; one crack in the scene at most; no damping word; one blink word at most.
- [ ] The builder exits 0. You return the prompt and three lines on what changed (which label became which act).

Worked examples, both forms, built from `examples/*.json`: `references/example_confession.md`, `references/example_threat.md`, `references/example_grief.md`, `references/example_comedy.md`.
