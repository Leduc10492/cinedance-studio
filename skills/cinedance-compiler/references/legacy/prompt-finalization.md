# Prompt finalization

Use this module for a new prompt, substantial rewrite, or whole-prompt review after integrating selected craft modules. For a bounded edit, check the changed span and relevant dependencies using D4 in the main skill. Improve the prompt within authorized scope; do not redesign the authored sequence.

## Verify the output structure

Follow the user's requested format or preserve the existing structure for a local edit. After a design stage, keep the design draft's form and add sections only as D3 allows. Otherwise use only needed sections in the main skill's default order, without empty or decorative headings. In that default format, local craft controls and inline performance remain in execution blocks; `AUDIO` is the dedicated sound section and `ACTING TASK` is added only where `performance.md` calls for the full form.

Give every fact one authoritative home:

- `STYLE PREFIX`: required project-level visual grammar, the only home for style, written by the writing rules in `style-prefix.md` (how things render, true in every shot), placed after the execution blocks and any `ACTING TASK`, before `AUDIO`
- `SCENE CONTEXT`: what this clip is about, written in every new prompt or full rewrite (see "Write the scene context" below); never style, a room layout, or camera
- `LOCATION MAP` (only when D3 calls for it): the fixed layout and practical light of a shared space the shots cannot convey themselves
- `ACTIVE REFERENCES`: exact active handles and limited duties
- `FORMAT MODE`: continuous-take or cut structure when it needs explicit declaration
- `SHOT` or `SEGMENT`: local composition, blocking, camera, physical action, physics, visible text, light, and ending state
- `ACTING TASK` (only where `performance.md` calls for the full form; otherwise performance is inline in the shot): scene direction, each performing character's motive, goal, obstacle, tactic, moment-to-moment eye-work, and the observable cues at weighted beats (`performance.md`)
- `AUDIO`: approved dialogue, speech behavior, ambience, effects, music, audio-reference duties, subtitles, and sound synchronization
- `GLOBAL CONTINUITY`: only a state shared by multiple execution blocks
- `POSITIVE CONSTRAINTS`: only a remaining essential visual boundary or demonstrated local failure guard with no earlier authoritative home

If two lines control the same pixels, motion, focus, state, or sound, keep the more specific one. Reusing a canonical handle or briefly reactivating one current asset feature is not duplication.

## Write the scene context

`SCENE CONTEXT` tells the reader and the model what the clip is about before the shots. Write it in Simplified Chinese, in plain sentences, in this order:

1. where and when, and who is in the clip; for one clip of a multi-clip episode, open with its position (第 1 段，共 3 段)
2. the situation: what the character wants or what has just happened
3. how it changes, in stages: the emotional turn as a sequence of steps the shots will show (慌 → 强装镇定 → 冲出去)
4. how the clip ends

Two to four sentences; up to five for a dense clip with several characters; one sentence for a single held mood shot or a product insert. Rules:

- concrete events and feelings in everyday words; no abstract theme ("关于错过与时间") and no mood adjectives without an event behind them
- no style, palette, film stock, room layout, camera, lens, or shot numbers: those have their own homes
- dialogue is summarized, not quoted; exact lines live in `AUDIO`
- everything it states happens in the shots, in the same order; it adds no event the shots do not show, and names no person who is neither seen nor heard in the clip
- it uses the same name or label for each character as the shots do
- it is the one deliberate overview in the prompt: situation and the turn in stages only. Gestures, prop handling, and exact actions stay in the shots; when a full `ACTING TASK` is used, motives stay there and are not restated here

Example:

```text
SCENE CONTEXT
清晨，海边小镇的老木屋。林夏睡过了头，被渡轮的汽笛惊醒，发现船已经离岸。她先是慌，又怕楼下的外婆听出来，强压着声音，最后决定马上冲出去追。
```

## Check visual and execution density

Execution blocks must carry the largest share of scene-specific information. Compress style, orientation, references, continuity, and constraints before reducing event order, active duties, camera destinations, contacts, or ending states.

For each execution block, confirm:

- the order the three rules set: spatial blocking (first frame, landmark anchor, facing, gaze, direction of travel, hands), then the lens block, camera, action, performance, the lighting lock, then material and atmosphere, then the ending
- every lock the diagnosis (`diagnosis.md`) called for this block

- a drawable opening image
- only the necessary screen and depth relationships
- a clear focus: a dominant visible change, coherent action chain, or intentional held state
- a coherent camera target and destination
- a readable cause and result when an action occurs
- material, atmosphere, or light response only when relevant
- performance that is visible at the current shot size
- an explicit ending image

Do not write to a word quota, depth-layer count, camera-term quota, or physics checklist. Delete a sentence that merely renames an earlier fact.

## Check camera, action, and performance language

- Keep the final drawable composition, optical result, physical camera placement, path, and ending frame. Remove comparisons with rejected lenses, rigs, angles, and coverage.
- Ensure every action phrase describes a visible, executable change or a materially readable held state inside the current interval.
- State each person's facing relative to the camera and direction of travel wherever coming and going could be confused. After a prop changes hands, the next shot that shows the giver says what their hands hold now; later shots name the prop only at its new place.
- Run the misreading check (`shot-design.md` step 5) on the final wording: compilation can create a misreading the plan did not have, for example by deleting the line that said she walks out.
- In `ACTING TASK`, keep inner content (motive, goal, obstacle, tactic) as the task; outside it, keep emotional direction only when a trigger and observable behavior make it playable. Every cue must be caused by the task at its beat; remove cue lists and emotion adjectives used as instruction. A restrained contrast may contain negative language when the held result is visibly grounded.
- Prefer a positive statement of the wanted state: a negation that names a failure (a wind-up, a glassy stare, a CGI look) can summon it. Short closing boundaries such as 无对白、无配乐 are fine.
- Judge negative wording by function, not by scanning for `no`, `not`, `never`, or `without`. Keep a precise current-interval boundary; remove correction history, duplicated negatives, and out-of-scope absences.

## Check timing, text, and capability claims

- Preserve authored time ranges; use timestamps as rhythm rather than frame guarantees unless editing an inspectable master.
- Do not invent exact timing, distance, speed, focal data, mass, or counts to sound production-ready. An approximate per-shot time range in a design draft is rhythm allocation, not invented exact timing; write it for every shot or for none.
- Preserve exact authored visible text. Recommend a prepared image or post-production when long text, complex typography, formulas, scores, or product specifications must be exact.
- Omit redundant UI settings unless the user explicitly requires them in the prompt; preserve exact supplied control strings and LUT names.
- Preserve platform-native handles exactly, but do not invent platform syntax or promise unsupported capability.

## Check language and delivery

- Use English uppercase headings for the default format; follow a user-specified structure or heading language.
- Write the prompt body in Simplified Chinese, whatever language the request or source prompt uses. Dialogue is the exception: every line stays in its source language, character for character; when it is not Chinese, `AUDIO` states the spoken language once (`audio-dialogue.md`).
- Check the content markers: every line in `{}`, every action-bound sound effect in `<>`, music in `()` when present, subtitles in `【】`, all half-width; no 「」 or “” standing in for a marker.
- Confirm the prompt contains a `STYLE PREFIX` after the execution blocks and before `AUDIO`, built from user-supplied style inputs, that every clause passes the two tests and the form in `style-prefix.md`, and that no style sentence sits in `SCENE CONTEXT` or a shot.
- Confirm `SCENE CONTEXT` follows "Write the scene context": present, concrete, in shot order, and adding nothing the shots do not show.
- Preserve exact handles, verbatim dialogue, names, titles, visible text, and necessary proper nouns.
- Do not append bilingual synonyms to camera terms, actions, sounds, or descriptors.
- Write positions against a concrete reference object (店里靠门的伞架、门外右侧的墙根); avoid 门内、里面、旁边 where the object could be read as inside something it cannot be.
- Confirm no English sentence remains in the body: snippets, locks, and template lines taken from craft modules or sibling skills are written in Chinese.
- Deliver only the prompt: no analysis, module traces, asset interpretation, QA, defaults, or notes, before or after it. A question that blocks delivery (the style gate, an unresolved director-level choice, an indispensable missing input) is asked before the prompt is written.

## Finalization result

The compiled text is ready when every active request in `CURRENT SPEC SNAPSHOT` is represented, execution blocks have opening and ending states, and controls do not conflict. This is text verification, not proof of reference availability, generation, visual quality, user acceptance, or publication. Recheck affected requirements after corrections; do not rerun every module without a new issue.
