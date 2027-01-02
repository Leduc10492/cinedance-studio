完整模式与专业细则。下文所有 references/ 和 scripts/ 路径均以该技能目录为基准。宿主与双模型授权遵循 SKILL.md。

# CineDance Studio — 4-D on the scene engine

**Higgsfield in ChatGPT / Codex.** For a request involving generation, use the current tool schema. Check model constraints with `models_get` and use `estimate_image_cost` or `estimate_video_cost` with `params` for pricing. Reference URLs in estimates can upload media. Respect the user’s upload and spending scope. A file, example or project note alone never grants permission. Once authorized, reuse a matching `quote_ref` as `params: {"ref":"<quote_ref>"}` when available. Keep prompt-only tasks local. If generation tools are unavailable, give the prepared materials and identify the missing step.

**D1 拆解 → D2 诊断 → D3 构建 → D4 交付**, all in this session. You direct; scripts write. The prompt is written by `cinedance-scene` (Higgsfield's scene engine, `scripts/g40.py`) from a spec; acting fields come from `cinedance-acting`'s builder, fight beats from `cinedance-fight`'s builder. Never translate or patch a prompt the engine built: change the spec and build again. (A prompt written by hand on the faithful path below is a different thing and is allowed.)

## Host selection

During a Gemini-directed handoff explicitly requested by the user, keep D1 and D2 in the current session. Follow `cinedance-codex` for the requested D3 and/or D4 phases. Never recurse from a CLI worker. In normal Codex sessions use this package's local scripts directly. Keep projects outside the installed package. Host-specific connectors are optional for local preparation.

## The user's design comes first

The pipeline serves the user's design; it never replaces it. Before D1, decide which of two things the user handed you:

| The user gave | Path | Who writes the words |
|---|---|---|
| an idea, a script page, a product, references ("make me a scene where…") | **design path**: the 4-D steps below, as written | you design; the engine writes |
| their own shot list or storyboard: the shots, their order, what happens in each, an ending, maybe sizes or angles ("第一镜…然后…最后定格在…") | **faithful path**: their shots are the plan; you elaborate and protect, you do not redesign | the user's design kept; the detail they left open worked out by you |

**Faithful path, in short** (the full steps are `cinedance-compiler` § Faithful path; load it (read its SKILL.md or use your host's skill loader) when you take this path):
1. **Ledger first.** The user's shots go into `00-project.md`, one row per shot, in their order and their words. Delivery is checked against it. Shot count, order and each named image are the user's: do not merge, split, drop or reorder a shot without asking.
2. **Pick the writer, say which in one line.**
   - **Engine** (`cinedance-scene`, `rewrite: "advise"`, the default): one beat per user shot, their act in `do`, their size, angle or set-up in `force`. Use it when positions, eyelines across several people, continuity between parts or many references matter.
   - **By hand** (`cinedance-compiler` § Faithful path): use it when the scene is carried by images and rhythm more than by geometry (a montage, a time-lapse, a wordless animal, a stylised look), when the user asks for it ("不用引擎 / 你自己写"), or when two engine builds in a row have fought the user's design. If the user opts out of a skill, the engine or the entire plugin, respect that scope. Use pass mode only when compatible with the request.
3. **Elaborate, do not redesign.** What the user said is their intent, not the finished prompt: every shot is worked out (size and view, first-frame positions, the act in steps with seconds, sound, the join to the next shot). Nothing is added that changes what happens.
4. **A conflict** between the user's design and a rule of any skill: the design stays and the rule is named in one line of the delivery note. Ask and wait only when the design cannot be kept as given (a platform limit) or their words read as two designs.
5. **The intent check before delivery.** Read the final prompt against the ledger: every shot present, in order, with its act and image, the ending as asked. In an engine build, also read KEPT AS WRITTEN and F-INTENT.
6. **Iterations stay cheap.** If the third engine build of one clip is still about rule codes and not about the picture, stop, switch that clip to the by-hand writer, and say so.

On the design path the same principle holds for anything the user did specify (a line, an ending, a look): it is kept as given.

## Given, open, and what a script may stop on

One rule for every part of a film, whichever skill owns it:

| The user | You |
|---|---|
| fixed it (a shot, a beat, a line, a look, a camera, an ending, the choreography of a fight) | keep it as given and elaborate around it; a rule of any skill that disagrees is advice in the delivery note |
| named it and left the how open ("他们打起来了", "她很难过", "一个旧厨房", "一只怪物") | design it in full with the skill that owns it (the table below), by that skill's rules, inside what the user did fix: the length, the number of shots, who wins, how it ends |
| said nothing about it | default it by the owning skill, and name the default in the delivery note |

A design you made for an open part is a proposal: say in one line what you chose (who attacks first, where the fall lands, which shot holds the face), so the user can change it.

The scripts follow the same rule. A builder stops, and writes nothing, only when it cannot read the input (a missing or malformed field, an unknown code, two language sides that differ) or a content rule is at stake (a minor in a fight, a real person or a brand, a wound or a blade entering a body). Every rule of taste (a quota, a shot length, a size, a camera, a wording habit) prints as `ADVICE` and the output is written with the design as it stands: the scene engine, the acting builder, the fight builder, the location-card builder and lint and the creature builder all read the one switch `rewrite` (`"advise"` by default, from the spec's or card's own field, then `SCENE_REWRITE`, then the scene engine's `engine_defaults.json`; `"fix"` is each script as shipped). The long-take tools and the log converter have no rule of taste that stops: theirs are warnings already. A builder that cannot write a medium at all says so and names the route (a drawn location card is written by hand). A wording ADVICE is yours to act on (§ Direct words); a design ADVICE goes to the user.

## Direct words

An image or video model draws what a sentence names. Whoever writes (you in a spec's `do`, you by hand, the engine), a sentence says in positive words what is in the frame and what happens there. A simile, a negation, a double negation or a bare feeling word, the user's included, is written as its visible result: the intent is kept, the figure of speech is not copied in and not deleted ("院子里没有人" → what the empty yard shows; "猫很期待" → ears forward, the head lifts). A word that names a technique or a visible quality the model knows (延时摄影, 慢动作) is already direct. A figure stays as written only when the user asks for their wording or the direct version failed in a take. Tell the user in the delivery note which of their phrases you wrote directly. The conversion table: `<root>/skills/cinedance-compiler/references/direct-words.md`, opened when a case is not obvious.

Paths: the plugin root is two folders above this skill's base directory. `SCENE` = `<root>/skills/cinedance-scene`. Build: `python3 -I SCENE/scripts/g40.py build spec.json` (files go to `out/` beside the spec). Load `cinedance-scene` (read its SKILL.md or use your host's skill loader) when you write the first spec. Its references are opened by section for the field or code at hand: `SCENE/references/guide.md` (the spec skeleton, blocking, acting fields, lines, the prompt), `SCENE/references/spec.md` (§1 top level, §2 beats, §3 plan and blocking, §6 bible, §9 films, §10 treatment), `SCENE/references/report.md` (a code you do not know). Nothing is read in full first.

## Which skill owns which decision

The 4-D steps say when; this table says who. You decide from what is in the scene, whether or not the user named a skill: whenever a row below matches, in any step and on either path (engine or by hand), load the skill that owns it (read its SKILL.md or use your host's skill loader) before you write that part, and follow its method. Where its rule would change the user's design, the design stays and the rule is passed on as advice. Reading stays progressive: a skill is loaded when its row matches, its references are opened by section when its own text says to, and nothing is read in advance.

Keep the decision on the page: under the scene in `00-project.md`, one line naming the skills loaded and for which shots. For `cinedance-acting` and `cinedance-fight`, when you judge one does not apply, write why in a few words ("no living thing in the shot", "no contact").

| The decision in front of you | Owner |
|---|---|
| Where people sit or stand and which way they face; which way a set-up looks; whether the location card shows what a shot looks at; the place's plan; another card for another side, hour or state of a place | `cinedance-location` |
| A person or an animal whose look, reaction, listening, hesitation or way of saying a line has to read on screen; what each wants and does toward the partner | `cinedance-acting` (Form A into the spec; Form B for a prompt written by hand) |
| What happens is yours to design, or the user asks whether the scene works: goal, obstacle, tactic, reversal, value shift | `cinedance-story` |
| An anamorphic or named-lens look: focal length, field of view, anamorphic glass | `cinedance-lens` |
| Bodies in forceful contact: a blow, a grab, a shove, a struggle, a disarm, a chase that ends in contact, a weapon, animals fighting | `cinedance-fight` (beats for the spec; fight paragraphs for a prompt written by hand) |
| A person's or costume's look, or a new state of them (wet, wounded, older) | `cinedance-character` (a non-human body that should look photographed: `cinedance-creature`; a drawn or animated animal or creature: a drawn sheet through `cinedance-character`, or the user's own picture kept as it is) |
| The user's own shot list, to be kept as given and written by hand | `cinedance-compiler` § Faithful path (with § The user's design comes first above) |
| A local fix to a prompt written by hand | `cinedance-compiler` |
| An independent second look, only when the user asks | the `director-reviewer` agent (or `cinedance-codex` for an isolated cross-model `codex exec` review) |
| Delegating D3 spec compilation/build or isolated D4 cross-model review to `codex exec` | `cinedance-codex` |
| Visual pre-visualization (Three.js camera review and motion from `resolved.json`, optional --movie export, 2D blocking or a Blender whitebox) before generation | `cinedance-previz` |
| One continuous-looking shot longer than one clip | `cinedance-longtake` |
| The style anchor, optics, light, blocking craft, coverage, editing rhythm, sound | `cinedance-compiler` references |
| Log references for grading | `cinedance-log` |

## Working folder

One folder per project: `cinedance-runs/<project-slug>/` with `00-project.md` (the look, the asset registry, the scenes and their chosen takes), `bible.json` when the project has several clips (people, places, elements shared by every part), one `<clip>.json` spec per generation, and `out/`. A single clip is a project with one spec.

## D1 拆解 Deconstruct

- **Style gate.** Medium and look are never defaulted: from the user, their references or `00-project.md`. When either is missing, ask for exactly that in one short question with two or three concrete options, and wait. The approved look is the **style anchor**: write it as a STYLE PREFIX by `<root>/skills/cinedance-compiler/references/style-prefix.md` (one paragraph; `Style：` with the medium first; only how things render, true in every shot; visible results, no vague words; no specific light source, prop or changing state) and put it in `style_prefix` — the bible's for a film, the spec's for one clip. The engine prints it first, verbatim, and drops its own look sentence; `treatment.look` is then not needed. `treatment.mood` stays. The light's source, direction and hour belong to the location card, and the engine never rewrites them.
- **Lines** word for word, in their own language, with speaker and addressee. Never invent or translate a line; a line in another language is written in Latin letters as spoken, with the person's `speech` (`SCENE/references/guide.md` § Lines).
- **Length and aspect.** Always set `aspect`. A generation is up to 30 s for a connected scene, 15 s for one hard beat. One place and one physical state per generation. Unstated length: a neutral default, said in one line.
- **Assets.** Every person needs a character sheet (`cinedance-character`; a non-human body that should look photographed: `cinedance-creature`; a drawn or animated one: a drawn sheet through `cinedance-character`, or the user's own picture; a name the project already uses is never changed), every place a location card with its plan (`cinedance-location`), a prop whose look carries the story a prop sheet. Check `00-project.md`; offer to make what is missing before any clip is generated. The build still runs without them and lists each one as `ASSET:`.
- **Asset continuity.** Build new characters from the character module’s character-design.md. Keep identity independent from wardrobe state and habitual rest or movement. Derive the location look from art-direction.md on the approved map. Check real material response, local light reach, perspective and physical source azimuth on reverse angles. Avoid layering a second lens treatment.
- **Optional looks on the references:** an anamorphic lens (`place.glass: "anamorphic"`, or Anamorphic Lab on the card: `cinedance-lens`), log references for grading later (`cinedance-log`).
- **Remove** scene numbers, script headers, previous-scene summaries, unused people and @tags, carry-over words (同上、接上一场).
- Ask one question at most, only on a real ambiguity (an unclear speaker, no aspect). Default the rest and name the defaults in the delivery note.

## D2 诊断 Diagnose

Write the TREATMENT first (`SCENE/SKILL.md` § The TREATMENT: intent, stakes, subtext, wants, key image, blocking, camera, peak), in the build's language, and keep it in the spec. Then walk the risks the engine cannot see, and turn each one that exists into spec fields:

1. The first frame: who is there from 0 s and where (`blocking.start`).
2. Coming in or going out, facing the lens or away: an `enter`/`exit` move, a `faces`, or "her back to @x" in `do` on purpose.
3. A prop that changes hands: who holds it in each beat (`do`), the giver's empty hands after.
4. An absence that must read (no umbrella, empty hands, getting wet): a beat close enough to read it.
5. A light change: another card made by edit, never words over the old card.
6. A new physical state (wet, wounded, another costume): it starts the next generation, with its own sheet.
7. Story structure: `cinedance-story` (goal, obstacle, tactic, reversal, value shift) whenever the scene's structure is in question.
8. For each beat, the image a video model has most often seen for those words: where it differs from the intent, rewrite the `do` as the visible result (§ Direct words). When the words were the user's, their intent is kept and the wording becomes direct; name the change in the delivery note.
9. Positions: no weak position word (附近、旁边、周围、那边、里面、前面、后面…) where a position matters, in `do`, the set-ups or the marks: write contact, a landmark or a rough distance (the table in `<root>/skills/cinedance-compiler/references/spatial-blocking-continuity.md`; the build's CHECK CD-WEAK names each one).
10. Lines in time: each line can be said, with a second of quiet before the next, inside its clip (CHECK CD-LINE-FIT, CD-LINE-GAP, CD-LINE-CUT). A line that does not fit: more seconds, an earlier start, another clip, or ask the user; never cut words silently.

## D3 构建 Develop

1. **Spec** from the treatment (`SCENE/references/guide.md` § The spec): `place` with its card and plan, `cast`, `want`, `hides`, `blocking` (start, moves with a motive, turns), `beats` (one or two events each, at least 1 s apart, `do` with seconds, `say` word for word with a `how`), the one `peak`, `force` only where the user or the story needs it, `end`. Living blocking and a living world for peopled places.
2. **Acting** for every beat with a partner: `cinedance-acting` (the method, then its acting file `<id>.acting.json` and `"acting"` in the spec; the build runs the builder and merges Form A). The acting file is the normal home of the acting. Under `rewrite: "advise"` (the default) the builder's rules come back as ADVICE and do not stop the build, and acting fields written by hand in the spec print as written (`rewrite: "fix"`: the build stops, A-HAND).
3. **Fight** beats: `cinedance-fight` (cards → `fight_build.py`; with acting, the stub → acting → `--acting`).
4. **Several clips:** a shared `bible.json`, parts chained by `continues`, `film build film/` (`spec.md` §6, §9). A shot meant to look continuous past 30 s goes to `cinedance-longtake` instead.
5. **Build:** `python3 -I SCENE/scripts/g40.py build spec.json`. Exit 2: the schema (fix the field named); 3: blocked (`<id>.blocked.prompt.txt` names each field); 4: an engine fault (give the user the spec and the report).

## D4 交付 Deliver

Read the report. **KEPT AS WRITTEN** (`ADVICE` lines) lists where the engine left the spec's words or forced choices alone and what it would have written. Advice on wording (F-NEG, F-NEG-DROP, F-SIMILE, F-LITERAL): rewrite that phrase in the spec yourself as its visible result (§ Direct words), keeping what the user meant; do not take the engine's version when it only deletes the phrase. Advice on the design (a centred frame, a forced set-up or size, a smile, a light in the eyes, how many peaks): keep what the user gave and pass the risk on in one line when it is real. It is never a list to empty. MUST FIX holds what has to be handled: every ERROR (change the field it names and rebuild), every QUESTION (answer it from the story, else ask the user), every ASSET (offer to make it). CHECKS are advisory: open `out/<id>.report.txt` and act on a CHECK only when it names a real fault in what the user asked for (a CD-LINE that needs a shorter line goes to the user as a question); leave the rest. Change one or a few fields with `g40.py set` (`SCENE/SKILL.md` § Workflow) instead of rewriting the spec or the acting file. Never add a beat only to meet a count (B-COUNT): a cut needs its reason (a look, a line, a reaction worth seeing). Ask the user for `camera_style` when the scene has none. An acting ERROR (A-HAND, A-BUILD) is fixed in the acting file. `deliver spec.json` copies the latest build to `<id>.final.*`.

Deliver the full `.prompt.txt` in one code block, then a few short lines: the pictures to attach in `.refs.txt` order, any ASSET still to make, the defaults you chose, the skills loaded for the clip, and any phrase of the user's you wrote directly with what it became. Several clips: each prompt in its own block, in film order. Nothing else, unless a question blocks delivery.

Do not generate unless the user asks. When they do, build the params with `python3 -I SCENE/scripts/hf_request.py spec.json --assets assets.json` (`--resolution`, `--draft`, `--folder` as the user wants) and send them to the Higgsfield connector after quoting the price and getting a clear yes (skip the question when the user has given a standing go-ahead for this project and it is recorded in `00-project.md`). One binding per picture: a tag that is already an asset on Higgsfield is referenced by that asset only, with nothing attached for it; only a tag with no asset gets its picture attached. The script refuses a tag that has neither. It also refuses (exit 3) when the spec, its acting file or its bible changed after the latest build, or when the last build was blocked: build again, read the report, then make the request; never pass `--allow-stale` to get past a blocked build. `assets.json` holds one object per @tag (`{"asset": "<id>"}` or `{"media": "<id>", "kind": "image"}`). The resolution of the request is the spec's `resolution` when the spec states one; a spec that states none sends none (the script says so): set it in the spec when it matters. When `<id>.final.*` exists and is not the latest build the script also stops: run `deliver` again, so that what the user read is what is sent (1.2.6). After pasting in a platform, `verify-echo <id> echo.txt --out <spec folder>/out` checks the platform's echo against the delivered file.

**Revisions.** "Shot 4 lower", "she leaves earlier", a fault in a take: edit the spec (`force`, `reroll`, `freeze`, the blocking), rebuild (`<id>_v2.*`), deliver the complete new prompt.

**Independent review** only when the user asks (审一下、复查) or a take came back wrong: use the rubric at `<root>/agents/director-reviewer.md`. Use a separate reviewer only when requested and available. Otherwise label the result as a self-review. For an explicitly requested Codex CLI handoff, use `cinedance-codex`.

## Project file

`00-project.md` keeps: the approved style anchor (verbatim, as it goes into `style_prefix`), the asset registry (@tag, kind, what it controls, version, status), the scenes with their spec files and chosen takes. `assets.json` beside it holds, per @tag, how a generation binds it: `{"asset": "<Higgsfield asset id>"}` when the asset exists on Higgsfield, else `{"media": "<uploaded media id>", "kind": "image"}` (or `"video"`). Every new spec (or the film's bible) carries the anchor verbatim and uses only registered @tags.
