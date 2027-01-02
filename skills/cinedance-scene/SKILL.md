---
name: cinedance-scene
description: "CineDance 道具设计与道具图、候选选片、项目资产换版、已有场景规格或 g40 pass 编译。普通分镜细化用 cinedance-compiler，创意用 cinedance-direct。专项 cinedance-fight, cinedance-acting, cinedance-longtake, cinedance-character, cinedance-location. NOT for fixing only the acting of a finished prompt."
metadata:
  version: "2.4.3"
---

# cinedance-scene

## 先选入口

已有项目按[项目资产](references/project-assets.md#继续项目)读取人物、状态、地点、道具和附件。构建、交付、平台参数共用同一份版本快照。只在新增资产、换图或平台回读时使用相应登记命令。

只做道具时，按[道具制作](references/prop-design.md)交付。只做选图、换版或恢复项目时，按[候选与选定](references/project-assets.md#候选与选定)操作。以上任务不启动分镜和构建。

普通提示词默认由当前宿主通过 Quick 内部调用本引擎的 scene 和 writer v2，原生规格带 `quick:true` 时保留已写切点与每句起收音。用户逐镜指定的内容用 cinedance-compiler，创意由 cinedance-direct 拆镜。只在已有规格、明确要构建或完整制作时进入下文。按镜检查表演和接触，双项均命中就都执行。手写表演经过引擎不证明执行过表演构建器。不要自行启动 Gemini、Codex CLI 或独立复审。

**Higgsfield in ChatGPT / Codex.** For a request involving generation, use the current tool schema. Check model constraints with `models_get` and use `estimate_image_cost` or `estimate_video_cost` with `params` for pricing. Reference URLs in estimates can upload media. Respect the user’s upload and spending scope. A file, example or project note alone never grants permission. Once authorized, reuse a matching `quote_ref` as `params: {"ref":"<quote_ref>"}` when available. Keep prompt-only tasks local. If generation tools are unavailable, give the prepared materials and identify the missing step.

> Higgsfield Talents Hub, higgsfield_scene_prompt_skill 2.4.3, adapted for CineDance Studio. The engine's report still prints the original Higgsfield skill names: read higgsfield-acting-director-skill as cinedance-acting, higgsfield-fight-choreography-skill as cinedance-fight, higgsfield-location-skill as cinedance-location, higgsfield-character-sheet-skill as cinedance-character, higgsfield-long-take-skill as cinedance-longtake.

**The script writes the prompt.** You turn the user's request into a TREATMENT, then into a spec. `scripts/g40.py` plans the shots (sides, set-ups, timing, cuts, camera moves) and writes the Seedance 2.5 prompt from it, checks it, and lists the pictures to attach and to make. The spec is the only source: a change is a spec edit and a rebuild. Never edit, translate or patch a prompt the script built, not even one word: change the spec and build again. (1.2.5: a prompt the user asked to have written by hand from their own shot list is allowed; `cinedance-direct` § The user's design comes first says when, and `mode: "pass"` below carries it through this engine word for word.)

## Intent first (on by default)

**The user's own design is never changed by the build.** What the user gave (their shots, their order, what happens in each, a light in the eyes, a centred frame, a forced set-up, size or angle, a smile, how many peaks) goes into the spec as they gave it and comes out in the prompt. The engine may add to it (set-ups, timing, the camera, the living frame); it does not replace it.

**Wording is yours, and it is direct** (house rule 8). The user's words are intent. Before a phrase goes into `do` or a brief, write a simile, a negation, a double negation or a bare feeling word as its visible result, so the meaning reaches the model (`<root>/skills/cinedance-compiler/references/direct-words.md` when a case is not obvious). The engine cannot do this for you: its F-NEG and F-SIMILE rewrites drop or swap the phrase by pattern and can lose what was meant, which is why they are advice.

- `rewrite: "advise"` is the default (`scripts/engine_defaults.json`; a spec's `rewrite` or `SCENE_REWRITE` wins). The text rewrites (F-NEG, F-NEG-DROP, F-EYELIGHT, F-SIMILE, F-SHINE, F-EYES, F-GLOW, F-LIGHT, F-LITERAL, F-THING, F-STILL, F-LENS-FACE, F-SCAR, F-DAMAGE, F-HELD, F-CENTRE) run on a copy only; the wide rule no longer replaces a forced set-up or tightens a forced shot; the acting builder's rules (A-SMILE, A-SIZE, A-PEAK, A-CLOSE, A-TIME, A-WORD, A-METHOD, A-BLINK and the rest) no longer stop the build; acting written by hand in the spec prints as written. Each of these is listed under **KEPT AS WRITTEN** as an `ADVICE` line with the words the engine would have written.
- **Reading an ADVICE line.** Two kinds. *Wording* (F-NEG, F-NEG-DROP, F-SIMILE, F-LITERAL, F-THING): the phrase is one the model reads poorly. Rewrite it in the spec yourself as the visible result the user meant and build again; say in the delivery note what their phrase became. Do not accept the engine's replacement when it only deletes the phrase. *Design* (F-CENTRE, F-WIDE, F-EYELIGHT, a forced set-up or size, a smile, the acting builder's A- codes): a choice the user made. Keep it, and tell the user the risk in one line when it is real. Never clear a design ADVICE by changing the user's choice, and never treat KEPT AS WRITTEN as a list to empty.
- `rewrite: "fix"` restores the shipped engine (every rewrite applied, the builder's FIXes blocking). Use it only when the user asks for the engine's own judgement.
- An animal with `eyes` in the bible gets that eye line in its close shots, pointed at the reference picture; with no `eyes`, the line points at the reference picture. A drawn or animated project (`medium: "drawn"`, or read from the style anchor) gives an animal its sheet's design, not "a real cat … a wet black nose".
- Switches that already existed and are easy to miss: `keep: ["F-…"]` skips a fix code silently; `force.view` picks the lens of a shot (`"29"` for a face from a distance); `cd_lens: false` drops the field-of-view blocks; `budget` (tokens) opts into a hard token cap and the squeeze ladder (unlimited by default so nothing is cut); `"acting": "hand"` prints the spec's acting fields as written.

## What you deliver

Per generation (one clip, up to 30 s):
- the prompt (`out/<id>.prompt.txt`); the first story shot starts at 0 s, so the clip is used as it comes;
- the pictures to attach, in order, with their roles (`<id>.refs.txt`); the settings (`<id>.settings.json`); the plain shot list (`<id>.shots.md`);
- the pictures still to make (`ASSET:` lines); the treatment and two or three lines on the main choices.

## House rules

1. **Off-centre by default.** The script chooses set-ups that keep each face off-centre, but prints no third or side words, and it rewrites centre words. Only when the user explicitly asks for a centred, symmetrical frame, set `force: {"third": "centre"}` on that beat (or top-level for the clip): its centred words print and the report says so (NOTE CENTRED). Never centre on your own initiative.
2. **The light comes from the location card.** The prompt never rewrites the card's light or hour, and the script never writes a sun disc, a flare or a backlit look. Match the approved card’s hard or soft source and local falloff. Preserve its shadow detail and surface response. Recompute screen direction from the physical key and each setup. CHECK F-SUN flags words for review, never a reason to soften a real source or relight a master. A scene at another hour or state than its card needs another card; the build asks for it (QUESTION). Never fix it with words.
3. **Truthful, specific acting, big where the moment is big:** body engaged, listeners react; a face turn or peak is close (eyes with mouth or jaw, breath), a hand one medium. Timed acts; one `peak`; no grins.
4. **No glowing or bright eyes; adults only.** Never work around a platform's content filter, and never retry a safety refusal: change the scene instead.
5. **Keep wording concise, with no hard token cap by default.** The engine does not squeeze or cut your design to fit a 2,000/2,400-token ceiling (`engine_defaults.json` sets `"budget": "none"`). If a spec explicitly sets `budget: <tokens>` (or `SCENE_BUDGET`), the squeeze ladder tightens to that window — cutting repeated body mechanics first, blocking and position words next, camera and handheld words last (CHECK F-SQUEEZE names every cut) — and reports F-BUDGET when still over.
6. **Assets → prompt → generation.** No keyframes, storyboards or start frames.
7. **Chinese prompts by default** (`lang` in `scripts/engine_defaults.json`), lines spoken as written: Seedance holds places, acts and reactions better in Chinese. `--lang en` only if the user wants English. Talk to the user in their language.
8. **Drawable words only.** The model draws every noun it reads: no camera, crew or production nouns, no "no X" (write the surface that is there), no simile whose vehicle is another object (write what it looks like), no feeling word standing alone (write the behaviour that shows it). This holds for the user's phrases too: their intent is kept, the wording becomes direct.
9. **CineDance 1.2: three principles for every change to this engine and every spec** (from the laundry probes, 5.12.2026: Seedance 2.5 rendered 66 of 66 planned cuts, 65 within 0.5 s, so cuts are the writer's to decide).
   - **Style and light.** Follow the [style rules](../cinedance-compiler/references/style-prefix.md). A source identifies the inherited look. Use `delivery.style_verbatim: true` only for an explicit lock with matching `delivery.style_source`. In a prose lighting plan, `place.light` gives sources and their initial state. Write `beats[].light` for exposure, colour and surface response per view. A later unchanged shot can give a reason in `light_hold` instead. Time a light change in `do`. Structured `place.light.key` rigs retain their native solver.
   - **No guessing.** Every shot, cut, light and prop in the prompt traces to the spec: a reason the writer gave, a user choice, or a picture. The engine adds no shots of its own (`cuts: "authored"`, the default; `cuts: "engine"` restores the 2.4.0 layout); a shot count a role asks for and the beats do not reach is CHECK B-COUNT, never a filler shot. Missing choices are asked or flagged, not filled: no `camera_style` is a QUESTION (live_handheld, poetic_handheld or plan; the user chooses per scene), a key light whose type its own words contradict is CHECK L-TYPE.
   - **Write the picture, not the technique.** Director terms become what the frame shows. A listener's reaction is their face, never a point of view (it rendered as the listener staring into the lens); a thing no one holds is inserted alone, with no hands; a near foreground that frames the view (a window, a porthole, a doorway) is CHECK C-FRAME (the model shoots through it).
   - **Pictures hold looks, words hold time.** A prop a shot is about needs its prop sheet (FIX P-SHEET; a paper bag held by words drew as a box). Words carry what happens when.
   - Rules are subtractive: a rule stays when a probe shows it changes the take; note the probe in its comment.

## Workflow

| The user gives | You do first |
|---|---|
| a scene in their words ("Night bakery. He sets the keys down. 20 s, 16:9.") | the TREATMENT, then the spec |
| a screenplay page (with notes) | split it into generations, then a TREATMENT and a spec for each |
| a spec (JSON) | build it as it is (add a `treatment` if it has none) |
| a rewrite ("shot 4 lower", "she leaves earlier") | edit the spec (`force`, `reroll`, `freeze`, blocking), rebuild |
| a finished one-shot paragraph | pass mode: the brief goes through word for word |
| a prompt written by hand from the user's own shot list, any number of shots (the faithful path) | pass mode too: `{"id", "mode": "pass", "aspect", "dur", "brief": "<the whole prompt>", "elements": [...]}`. Under `rewrite: "advise"` the text is kept as written (an @tag gets its space; a camera noun becomes the view word, 机位 → 视点, 摄影机 → 画面, counted in the report line CAMERA WORDS, and `keep: ["F-DRAW"]` leaves it; every other rewrite the engine would make is an ADVICE line naming the words it would change; the settings count the shots and cuts of the brief's shot heads) and the build gives the reference order, the settings, the payload and the echo check. With no `cast` in the spec the prompt carries its own reference list: the engine prints no reference rows, place row or design lines before it (a bible prop the brief names is an ADVICE line), and the pictures to attach are the @tags of the brief in the order it first names them |
| a finished prompt whose acting is to be fixed ("the faces are dead, fix it") | `cinedance-acting`: it keeps the shots, lines, places and references and changes only the acting. To build it here too: a one-shot paragraph goes through pass mode word for word; a prompt of several shots becomes a spec (the user's shots as `force`, the lines word for word) with that skill's Form A. Without that skill, say so and offer a spec rebuild |

1. **Intake.** Read the request and any pictures. Ask **one** short question only on a genuine ambiguity (an unclear speaker, no length or aspect); default the rest and name it in the delivery note.
2. **TREATMENT** (next section). Write it before anything else and keep it in the spec as `treatment`.
3. **Split** into generations: up to 30 s for a connected scene, 15 s for a hard single beat. One place and one physical state per generation: a new state (wet, wounded, another costume) or place starts the next.
4. **Write the spec from the treatment** (skeleton: `references/guide.md` § The spec; a field you are unsure of: `references/spec.md`, that section only). Play every story beat on screen, in order.
5. **Build:** `python3 -I scripts/g40.py build spec.json` (`--lang en`: English, files `<id>_en.*`), into `out/` next to the spec (`--out DIR` to change).
6. **Read the report.** Fix every ERROR; answer every QUESTION (from the story, else ask the user); list every ASSET. CHECKs are advisory: act on one only when it names a real fault in what the user asked for.
7. **Deliver** the files of the latest build unchanged (`deliver spec.json` copies them to `<id>.final.*`). A bundle is stamped with the spec, acting file and bible it was built from (`<bundle>.spec.md5`): when one of them changed after the build, or the last build was blocked, `deliver` copies nothing and `hf_request.py` writes no request (exit 3) until the spec is built again. The same prompt text with another length, aspect, resolution or set of pictures is a new version, so the length and aspect of a request are always those of the spec; its resolution is the spec's when the spec states one (1.2.6). `hf_request.py` also stops when `<id>.final.*` is not the latest build (deliver again, or `--latest`), and looks the spec up beside the build folder when it is called with an id. After pasting, `verify-echo <id> echo.txt --out <spec folder>/out` compares the platform's echo with the delivered file.
8. **Revise** on request: edit the spec and rebuild (`<id>_v2.*`). Change one or a few fields with `python3 -I scripts/g40.py set spec.json 'beats[2].force.view' 47` (also on the acting file and the bible) instead of writing the whole file again. `reroll spec.json --shot N`, `force`, `freeze spec.json --shot 2,5`; `--fresh` after changing the place, its set-ups or the beat order.

## The TREATMENT

Before the spec, turn the request into seven short answers, in the build's language (or `{en, zh}`), each a fact you can film, written positively:

| Field | Answer |
|---|---|
| `intent` | what happens, in two or three sentences with the @tags; keep the user's own actions, props, character details and ending image in their words and order |
| `stakes` | what each person wants from the other and what it costs |
| `subtext` | what is under the words (never a line) |
| `wants` | per person, the want in four or five words |
| `key_image` | the one frame to remember |
| `blocking` | how the bodies use the space and how the distance changes: who closes in, who backs off, where the turn moves them |
| `camera` | whose side we are on when, and the one shot that is different (low, high, close) |
| `peak` | the second and the act of the big moment |

Add `mood` and `look` (film words: stock, grain, where the dark falls; never the light, which is the card's). Never quote a line in the treatment.

Then fill the spec from it: `wants` → `want` and the beats' `wants`; the hidden feeling → `hides` and one timed `leak`; `blocking` → `blocking.moves`, each `how` carrying the motive; `camera` → `force`; `peak` → the `peak` beat, its `key` and `turn`; the user's actions → `do`, word for word, with their seconds; the ending → `end`. The story paragraph prints `intent`, `stakes`, `subtext`, `peak`, `mood`, `look`, `key_image`.

**Worked example:** `examples/worked_example.md` (spec `examples/worked_kitchen.json`).

## Build and read the report

Exit 0: a prompt is written (CHECKs, ASSETs and QUESTIONs never stop it); 2: the spec or bible breaks the schema (with the field's path); 3: blocked, `<id>.blocked.prompt.txt` lists each error with the field to change; 4: no prompt: tell the user it is an engine fault and give them the spec and the report.

The report on screen opens with the header and the shot table (`C` in the `3rd` column: centred on request), then:
- **MUST FIX**: **ERROR** (blocked: change the field it names); **QUESTION** (answer it from the story, else ask the user exactly that, in their language, with what the build assumed); **ASSET** (a picture to make).
- **CHECKS**: one line, the codes and their counts. Advisory: open the full report only when a code bears on what the user asked for.
- **NOTES**: one line, how many things the script changed by itself.

The full report (every CHECK with its advice, every NOTE) is always written to `out/<id>.report.txt`; `--verbose` prints it. Look up a code you do not know in `references/report.md`.

## Where the rest is

Open only the section the task needs (`references/guide.md`, by heading):

| Section | What it covers |
|---|---|
| The spec | the spec skeleton and every top-level field; shots, sizes and camera |
| The place plan and the blocking | marks, spots, set-ups; start, moves, turns; living blocking and living world |
| Acting tasks | the acting file and what each acting field prints as |
| Lines | length, room around a line, delivery, voice, other languages |
| Write what is there | drawable words: absences, sizes, positions, looks outside the shot |
| The prompt the script writes | the five parts, the service opener, what force cannot override |
| References you need | character sheets, prop sheets, location cards |
| Films, modes and commands | bible and continues, camera_style, geometry, frame words, modes |
| CineDance rules (1.2.0) | style anchor, lens blocks, reading window, weak words, line timing, one name per person |
| Files | scripts, references, examples, tests; going back to older engine versions |

Every field: `references/spec.md` (by section); every report code: `references/report.md` (look up the code you got); every value: `references/vocab.md`; `python3 -I scripts/g40.py schema` prints the schema.
