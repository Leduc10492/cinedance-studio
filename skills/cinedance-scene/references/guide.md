# cinedance-scene · guide

The sections SKILL.md leaves out. Open the one the task needs; nothing here has to be read in full first.

## The spec


An abridged spec (full ones: `examples/worked_kitchen.json`, `examples/worked_bakery.json`):

```json
{"id": "bakery_train", "aspect": "16:9", "dur": 20, "place": {"card": "@bakery", "plan": {"…": "…"}},
 "cast": ["@ines", "@teo"],
 "treatment": {"intent": "Night bakery: @teo tells his mother @ines he is taking the morning train; she keeps kneading.",
               "key_image": "two pairs of floury hands in one lump of dough", "peak": "at 17s he sinks his hands into the dough"},
 "want": {"@teo": "to leave with her blessing"},
 "hides": {"@ines": "that she knew he would go"},
 "blocking": {"start": {"@ines": {"at": "table_right"}, "@teo": {"at": "back_door", "faces": "@ines"}},
              "moves": [{"who": "@teo", "to": "table_left", "t0": 2, "t1": 4}],
              "turns": [{"who": "@ines", "faces": "@teo", "t": 13}]},
 "beats": [
  {"type": "talk", "who": "@teo", "to": "@ines",
   "do": "@teo stops across the table from her, the shop keys in his fist",
   "say": {"who": "@teo", "line": "I'm taking the morning train.",
           "how": "tells her warmly, eyes on her hands"},
   "by": "at 5s sets the ring of shop keys down on the flour beside her hands",
   "why": "it has to be said before she looks up",
   "listens": {"who": "@ines", "by": "her hands keep folding the dough, slower"}}]}
```

| Field | What to write |
|---|---|
| `id`, `aspect`, `dur`, `cast` | file names; `21:9`, `16:9`, `9:16`, `1:1` (always set it); seconds; the @tags |
| `place`, `bible`, `sound` | a place key of the bible, or the place as an object (card, plan, set-ups, light); a film shares one `bible.json`; `sound`: this clip's own sound bed |
| `treatment` | the TREATMENT above |
| `want`, `hides` | per person: the scene's objective; the feeling kept back (give it a `leak`) |
| `blocking` | `start`, `moves`, `turns` on the place's plan (next section) |
| `beats[].do` | the action as it is seen: the start state, each event at its second ("at 15s he holds out the envelope"), the end state. It prints as written |
| `beats[].say` | the lines word for word, with their delivery in `how` |
| `beats[].t`, `peak`, `key` | the beat's seconds: whole seconds, 3 s or more, one or two events per beat (an action beat about 3 s); the one big beat; the key event's second, 1 s or more after its cut, 1.5 s before the next (2.4.2, a fight clip: a blow shot of 2–3 s, its key event 1.0 s before the cut, only the peak 1.5 s; the look before the blow in `by` 0.3 s after the cut) |
| `beats[].force` | the user's choice for this shot: `setup`, `angle`, `size`, `move`, `third`, `on` (2.4.2: the @tag whose face the shot frames; in a fight a close blow frames the one it lands on by default), … |
| `end` | the last frame |

**Shots, sizes and camera.** The engine lays out the shots (`shot_layout: "live"`): one or two events per shot, an action shot 3 s at most, one story cut per 3 s or more (10 in 30 s), the spectacular moment (the peak's key event, a fall, a crash, a splash) in its own shot, 30 % or more of the story shots close or tight (2.4.3: on renders a chest shot came out about as wide as a medium one, so chest no longer counts), the peak close or tight, never one set-up twice in a row. It cuts a beat at an event when there is room, moving the later seconds of that beat by 0.6 s at most to make it (NOTE F-SHIFT names each); otherwise it says where (B-DENSE, B-ACTLONG, B-CUTS, B-SIZE30, B-PEAKSIZE, B-SAMESETUP). So write one or two events per beat, at least 1 s apart (1.4 s around a key event or a line; 1.5 s is safe), so the engine can cut between them; keep action beats about 3 s; leave `size` to the engine, give the face beats that should read close `force.size: "close"` (the engine itself lifts a medium face shot only to chest, which B-SIZE30 does not count), and force a medium only when the user asks. Every shot is handheld and alive; a still frame only when the user asks (`force.still: true`), at most one per scene (C-STILL).

Every free-text field takes a string in the build's language, or `{"en": …, "zh": …}` (no translation: CHECK F-LANG). `python3 -I scripts/g40.py schema` prints the schema; `references/vocab.md` lists every value; an unknown field is a CHECK F-SCHEMA.

## The place plan and the blocking


The plan is a flat top view in metres in the place's `plan`: `x` to the right of the card's view, `y` away from its camera; facings in degrees clockwise from above (`0` along the card's view). Draw it from the card by eye.
- `marks`: the things of the place (a point `at`, a wall or row `line`, a table `box`), each with its name in `en`/`zh`; `exit: true` for a way in or out (on a spot too), `low: true` for a table or a parapet. Name a room by what it is, not by a thing in it ("the insulated outer door", not "the door to the boot room": the model draws boots; CHECK F-PLACE-THING).
- `spots`: where people stand, with the words the prompt prints ("at the steel table, on the shelf side").
- set-ups `A`–`E`: a camera position `at`, `facing`, its words, a `near` thing close to the lens. All on one side of the line between the two main people; per speaker, one set-up behind the partner's shoulder, within 25° of the line from that shoulder to the speaker's face.

The blocking: `start` (`at` a spot, a mark, `[x, y]` or `"off"` with `beyond` an exit; `faces`; `pose` "sits", "lies", "kneels"), `moves` (`who`, `to`, `t0`, `t1`, `enter`, `exit`, `how`, `pose`), `turns` (`who`, `faces`, `t`). The script computes the line of action, the set-ups, whose face each sees, left and right in each frame, and where everyone ends. A move to an unknown spot, of someone absent, or a jump without a move blocks the build (exit 3).

**Living blocking.** Nobody stands on a mark and talks: every beat gives someone a move with a motive; distance tracks the power (who presses closes in, who yields steps away or puts a counter or door between them); the staging changes at the turn; use entrances, exits, landmarks and props; turn away and back; stage in depth. A static scene is a CHECK B-STATIC (tip B-LIFE sums it up). See `references/spec.md` § Living blocking.

**Living world.** A peopled place gets `life`: 2–4 background mini-scenes by distance (`where`: near, mid, far, all, edge; `who`, `does`, `talks`), each on its own task, out of step with the story and with each other; `life_dense: true` packs the frame edges. Reactions to an event run out of step: the nearest first, the next a beat later, one keeps working (CHECK B-UNISON on "everyone turns", "in unison"; CHECK F-LIFE on a peopled place with no `life`).

## Acting tasks


The model plays acts, not moods. Every beat with a partner gets a task. **CineDance 1.2.1: the acting is always built by `cinedance-acting`'s builder, never written in the spec.** Work its method, write the acting file `<id>.acting.json` beside the spec (`people` with want, hides, tell, task, voice; `tone`; `direction`; `beats`: one entry per scene beat, in order, holding only the acting fields: `by`, `why`, `say` with act, colour, cause, shape, `turn`, `leak`, `face`, `lands`, `listens`, `sfx`, `react`; `{}` for a beat with none) and give the spec `"acting": "<id>.acting.json"`. The build joins it to the scene's beats (type, who, to, t, thing, peak, key, do, end and force stay the spec's), runs the builder and puts Form A in the spec (`scripts/acting_pass.py`). A FIX of the builder stops the build (ERROR A-BUILD: change the acting file); acting written by hand in the spec (`want`, `hides`, `plays`, a beat's `by`, `say`, `leak`…) stops it too (ERROR A-HAND), and the build writes the acting file from those fields to start from. The builder's room rules fix beat lengths: a beat with a line 4 s or more, nothing within 1 s of a cut, the peak's acts 1.5 s before the end. The table below says what each field becomes in the prompt:

| Field | What to write |
|---|---|
| `to` | the @tag the beat is played toward (present in the beat) |
| `by` | one physical act aimed at `to`, starting with its second: "at 5s slaps the ticket flat on the counter" |
| `why` | its cause, short, third person: "she has carried it all the way here" |
| `wants` | the objective toward `to`, as "to …" |
| `leak` | the one visible, timed tell of a hidden feeling: "at 11s her thumb presses deep into the dough, once" |
| `turn` | `{"t", "cause", "by"}`: the second the tactic changes, why, and the new act |
| `lands` | the visible result in the partner |
| `listens` | `{"who", "wants", "by"}`: the listener's task during the partner's line |
| `face` | one held face ("his eyes steady on her, his mouth closed after the last word"), on the peak too |
| `peak` | `true` on the one beat whose act is the big feeling |
| `tasks` | per person: `wants`, `against` (what stands in the way, as a noun phrase: "the setting sun and the old man's worry", never a sentence), `tactic`, `hides`, `eyes` (a job for the eyes), `inner` (one unsaid thought); printed in place of a feeling label (`plays`); with the scene's `direction` |

- **One act, aimed, at a second, with its cause.** A hidden feeling leaks through one timed tell (a `hides` with no `leak` renders as nothing).
- **A reaction is a stop**, never a stock face: the work stops where it is, one channel moves (only the eyes go to the door), a beat, then a decision. Eyes widening, gasps, "shocked" play as theatre (CHECK F-LITERAL).
- **Motives print as written** (`want`, `wants`, `why`, `hides`): write them positively. Never negate a feeling: write the holding as an act ("at 18s she presses the back of her wrist under one eye, once"). No smile words (smile, grin, smirk) in any field, the act included: they render as grins; a smile the user asks for is a face event in a close-up ("the outer corners of her eyes crease") or an act of welcome with the hands. Laugh words only in the laugh beat (CHECK F-SMILE). One intensity word at most.
- **Third person only, and nothing after a line's quote**: both get spoken aloud. Subtext is an act beside the line. No light near an eye; a scar is "an old flat pale line 2 cm long, the same tone as the skin".

## Lines


- **Short:** 2–8 words, spoken grammar, at most two short sentences; no "…" or scripted "um".
- **Room around each line:** 1 s of picture after the cut before the first word, about 0.7 s after the last: a beat with a line is 4 s or more (the clip's last, 5 s).
- **The delivery (`how`) is a speech act + ONE live colour + the cause or the business**: "tells her warmly, eyes on her hands". Colours: warmly, sharply, wearily, briskly, urgently, nervously; lightly, gently and plainly sound flat. No damping words: flat, level, even, monotone, low, quiet, soft, calm, slow, slowly, cold, dry, unhurried, word by word.
- **Voice** per person (`people.voice`, or from cinedance-acting's Form A): the language and the accent with its markers, the age, at most one timbre phrase ("English with a General American accent, hard R's, open vowels, about forty-five, a little hoarse"); no volume, pace or damping word.
- A question and its answer: one shot or across one cut. A line never names its speaker's hidden feeling: the `leak` does.
- **Another language** (the person's `speech`: "Dari", "Pashto", "Arabic"…, optional `accent`: "Kabul"): write each line in Latin letters as it is spoken; the prompt names the language once. A line's optional `gloss` (its meaning) never reaches the prompt: it goes to `<id>.shots.md` and `<id>.lines.srt` for subtitles.

## Write what is there


- An absence as the surface that fills its place; a size in measures; one limb as one limb; a position as a place word ("on the shelf side of the table"), never "left of X" or "on his right".
- No sides, camera, lens, light or frame words in `do` or the acting fields: the script writes the frame, the move, the card's light, timing, weather and physics. A stop is an act with its cause, not a place at a second ("at 6s she stops at the ladder": CHECK F-BLOCKSEC). A look at someone or something outside the shot names them and where they are in the place ("her eyes go to @teo at the back door"), never the frame's edge (the same rule in cinedance-acting).
- The script rewrites what slips through (a simile, shine on a face, own-side positions, a centre word), each in NOTES; spoken lines are never touched. `keep: ["F-…"]` skips a rewrite the user asked around.

## The prompt the script writes


Five parts: (1) **the story paragraph** (the treatment, the card's light, the weather, the key image); (2) **the pictures**; (3) **the lines** with speaker and second; (4) **the shots**: size, angle and the handheld move in film words, with no third, side or position-at-a-second words (`frame_words: "full"` prints them), then `do` as written, the acts with their causes, a move whose `how` adds a motive, and the lines, in time order, the last frame; (5) **one closing line**: format, cuts, camera, sound, continuity, physics (the body mechanics of a hit, said once here). CHECK F-INTENT: a `do`, a line or the ending image missing. `--writer classic`: the block layout (`references/spec.md` § 11).

**The service opener.** Off by default: the first story shot starts at 0 s, no trim needed. Turn it on (`opener: true`) only when the user explicitly asks for it: the clip opens on a 1 s wide with everyone at their spot, carved out of beat 1 (trim the clip at its first cut). The seconds of cinedance-acting (Form A) and cinedance-fight are clip seconds that leave 0–1 s for this opener: with it off they stay valid, and 0–1 s plays as the start of the first story shot; with it on, use them as they are, except that a line or an act less than 1 s after the opener's cut moves to 1 s after it (a NOTE). `force` wins over every choice but two: no story wide repeats the card's view (F-WIDE), and a look on a back moves to a shot that sees the face (F-FACE); a back kept on purpose: "her back to @x" in `do`.

## References you need


A costume held only by words drifts. The build lists every missing picture as an `ASSET:` line (made ones: `elements` or `--have FILE`).

- **Character sheet** (the `cinedance-character` skill): one per person, costume and physical state; a stranger with no picture in `elements` is drawn by words (CHECK F-STRANGER). Without the skill: one 16:9 image, three views (close-up on grey, full figure front and back), soft frontal light, an ordinary adult face, the whole costume.
- **Prop sheet** (optional): a prop whose look carries the story.
- **Location card** (the `cinedance-location` skill): one per place, hour and state. Without the skill: one wide three-quarter view, one motivated light, soft matte low-key, no sun disc or flare in the frame, the routes readable, empty of people and lettering; another hour is an edit of the first card. No card yet: describe its light in `place.light`, then make the card to match.

## Films, modes and commands


A film shares one `bible.json` and chains its parts by `continues`; `film build film/` builds them in order. Acting prints as one plain paragraph per person (`acting_style: "tasks"`: the task lines). The camera (`camera_style`): `"live_handheld"`, the default, every shot handheld and alive; `"poetic_handheld"` (drifting toward light, hands and faces, the sharpness wandering); `"plan"` (the 2.3.2 camera: inserts, points of view, wides, the opener and the held reaction locked). The frame geometry (only people in a shot's own frame named in it; B-THIRD, B-AXIS, B-SETUP3) is on; `geometry: false` or `--geometry off` turns it off. It chooses the set-ups; the prompt prints thirds, sides and positions at a second only with `frame_words: "full"` (`--frame-words full`). `shot_layout: "plan"` keeps the 2.3.2 shot layout. Modes: `scene` (default), `face` (one face, one slow push), `pass` (a finished brief, word for word): `references/spec.md`, sections 4 and 9.

## CineDance rules (1.2.0)


Four CineDance rules sit on top of the engine (`scripts/cd_rules.py`, wording in `scripts/lib_cd.json`); the five parts stay as they are.

- **Style anchor.** `style_prefix` (the spec's, else the bible's; a bible's older `style` is read the same way) prints first, verbatim, as the STYLE PREFIX (`风格：` added when it does not open on `Style：`); the story paragraph then drops its own look sentence. Write it by `cinedance-compiler/references/style-prefix.md`. CHECK CD-STYLE: no anchor, or a vague word, a quality stack, a specific light source, a negative, a clause label out of order.
- **Lens blocks.** The shot's view prints as its block of the CineDance field-of-view library (`cinedance-compiler/references/camera-optics.md`: 107, 84, 63, 47, 29, 18, 8° for the engine's 10) on the first shot and on every shot whose view changes. They are never squeezed. The view itself is still the engine's choice (`force.view` to choose it).
- **Reading window (no hard cap by default).** Concise prompts are encouraged, but `engine_defaults.json` sets `"budget": "none"`, so the squeeze ladder does not run and nothing is trimmed silently. Set a positive `budget` (tokens) in a spec (or `SCENE_BUDGET=<tokens>|on`) to opt into the squeeze ladder; the style anchor and the lens blocks are never cut.
- **Weak position words.** CHECK CD-WEAK names 附近、旁边、周围、一带、那边、某处、不远处、门内 and a bare 里面、前面、后面 in the spec's own words (set-ups, marks, `do`…): write contact, a landmark or a rough distance. The engine's own position templates already say 紧挨着, 贴着.
- **Line timing.** LINES gets "the voice close and clean" with any line, and "a second of quiet before and after each line" with two or more. CHECK CD-LINE-FIT (a line runs past the clip), CD-LINE-GAP (under 1 s of quiet before the next line, or an overlap), CD-LINE-CUT (a line runs past its shot's cut). A line never loses words silently: more seconds, an earlier start, another clip, or ask the user.
- **One name per person.** A person's @tag is the name of their picture in Higgsfield (`sheet` = the tag, as `@abel` in the examples), so the pictures row and every shot use the same name. A new costume or state gets its own picture under `costumes` / `states`, and the person keeps their tag. CHECK CD-TAG names a person whose tag and picture differ.
- Switches: `cd_rules: false` (all four off), `cd_lens: false` (the lens blocks off).

## Files


- `scripts/g40.py`: the engine (standard library only); `g40.py set FILE PATH VALUE` edits fields of a spec, acting file or bible in place; `scripts/hf_request.py`: the latest build → the params of one Higgsfield generation (an existing asset is referenced, only a tag with no asset is attached); `scripts/writer.py` writes the prompt (wordings in `lib_writer.json`); `engine_defaults.json`: the build defaults; `scripts/cd_rules.py` and `scripts/lib_cd.json`: the CineDance rules above (its `overlay` section joins the words overlay).
- `references/`: `spec.md` (every field, the treatment, the prompt's form), `report.md` (every code), `vocab.md` (every value).
- `examples/worked_example.md` (request → treatment → spec → prompt; spec `examples/worked_kitchen.json`); `examples/worked_bakery.json` (every acting field).
- `scripts/tests/`: the regression tests `test_engine_2_3_1.py`, `test_engine_2_3_2.py`, `test_engine_2_4_0_camera.py`, `test_engine_2_4_0_frame_words.py`, `test_engine_2_4_0_layout.py`, `test_engine_2_4_0_sizes.py`, `test_engine_2_4_1_insert.py`, `test_engine_2_4_2_fight.py`, `test_engine_2_4_3_close.py`, `test_cd_1_2_0.py` (the CineDance rules); run each with `python3 -I scripts/tests/<file>`.
- **Back to 2.3.2:** `camera_style: "plan"`, `frame_words: "full"` and `shot_layout: "plan"` together give the 2.3.2 prompts byte for byte (a spec with `camera_style: "poetic_handheld"` keeps it and adds `squeeze_ladder: "plan"`, the 2.3.2 squeeze order); since 2.4.1 add `insert_move: "face"` as well, since 2.4.2 `fight_shots: "2.4.1"`, since 2.4.3 `blow_swing: "at"`. **Back to 2.4.1:** `fight_shots: "2.4.1"`, `insert_move: "inserts"` and `blow_swing: "at"`. **Back to 2.4.2:** `blow_swing: "at"` (and no `close_word`, or `"jinjing"`); the B-SIZE30 count of 2.4.3 is a report change only.

