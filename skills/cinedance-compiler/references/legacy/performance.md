# Performance: acting task + observable cue

Character performance is driven by an acting task: the character is invested in a tactic for reaching a goal. Always think the task through. How much of it is written into the prompt depends on the scene:

- **Default — inline:** inside the shot where it happens, one or two sentences: what the character is trying to do, and the one visible sign of it at the moment that matters (「朝门口瞟了一眼，像在确认楼下没人听见」). No separate section.
- **Full `ACTING TASK` section:** when the user asks for it, or the scene's value is in the performance: dialogue between two or more characters, a sustained emotional exchange, or listening and reacting held on close shots. Then the inner content (shared scene direction, motive, goal, obstacle, tactic) is written out, because it gives the model a mind to play rather than a face to arrange. A single character's silent reaction, even on a close-up, stays inline.

In both forms, where the task shows on the body or face at a specific beat, name that one camera-readable cue, so the key moments are precise.

The task method is the `cinedance-acting` in this plugin; load it for any scene with dialogue, an emotional turn, listening, or a character the camera holds on. This module defines how that method is written in a CineDance prompt and how observable cues join it. When the two seem to conflict, the task comes first and the cue rules below decide what may be added.

## Build the task (from the acting skill)

Work in this order; read the whole scene before directing anyone.

1. **Scene direction:** one shared, usually unspoken direction every character in the scene plays toward. Never the film's theme or reveal.
2. **Motive:** each character's own reason for pushing that direction.
3. **Goal:** each character's personal fight inside the scene.
4. **Obstacle:** what presses against the direction; what one crack would cost.
5. **Tactic:** what the character does to the partner, moment to moment, with eye-work written as purposeful action (「来回看她的两只眼睛，找她信不信他的迹象」), keyed to the actual lines or shot times.
6. **Physical channel:** the visible behavior the task travels through (packing, writing, walking, the hands on a receiver). Every character in the scene gets one.

## Add observable cues (the CineDance layer)

A cue is the visible place where the task shows. It is allowed only when it is caused by the task at that moment. A cue with no task behind it is choreography; remove it.

- **Where cues go:** at most one or two per beat, and only at beats that carry weight: a turn caused by a trigger (a line, a sound, a sight), the point where the obstacle breaks through or the line cracks, a held restraint, and the reaction of a listener the camera is on. Ordinary beats carry the tactic and the eye-work only.
- **How cues are written:** the physical result, after its cause. 「那个名字一出口，他的下颌咬紧，眼睛不再眨」 — not 「他看起来很生气」, not 「眉毛抬起、嘴唇发抖」 as a list.
- **Restraint:** describe what remains held: moisture gathers without falling, a caught breath, a hand that tenses and settles. Do not add tears, trembling, or clenched fists by default.
- **Size:** match the cue to the shot. A close-up can carry lids, breath, mouth, and eye movement; a medium or wide shot needs posture, tempo, distance, or a hand. Never ask for facial micro-detail the camera cannot read.
- **Vocabulary:** choose cues from `craft/performance-library.md` and write them in Chinese; never copy a whole row.
- **Never:** emotion adjectives as instruction ("sadly", "nervously"), a cue that contradicts the tactic, or the same cue in every beat.

## Where it goes in the prompt

- `ACTING TASK` comes after the last `SHOT` or `SEGMENT` and before `STYLE PREFIX` and `AUDIO`. Open it with one `SCENE DIRECTION` line when two or more characters share the scene, then one block per performing character.
- `SHOT` / `SEGMENT` blocks keep blocking, physical action, and contact: where the body is and what it does. They do not repeat motive, goal, or tactic. A cue lives in one place: the moment-to-moment line, or the shot where it is the dominant visible change — never both.
- `AUDIO` keeps the exact line, vocal delivery, lip sync, and timing. In moment-to-moment, quote only the first words of a line as a key, exactly as in `AUDIO`.
- When the full section is used, write an `ACTING TASK` for every character with a performance beat. A silent background character with a beat gets a two-line form (GOAL, TACTIC). A crowd gets none: its behavior stays in the shot. A product film or mood piece with no performer gets no `ACTING TASK`.
- A character whose face is never shown still gets a task; name the channel (back, hands, walk, stillness).

```text
ACTING TASK
SCENE DIRECTION (shared, unspoken): <one line>

<NAME> (the work is in <the eyes / the hands / the walk>):
MOTIVE: <his fuel>
GOAL: <his personal fight>
OBSTACLE: <what presses against the direction>
TACTIC: <what he does to the partner, eye-work as action>
Moment to moment:
— "<first words of the line>" — <verb at the partner + what the eyes check>
— <SHOT n or the trigger> — <tactic>; <one cue where it shows>
— <where the line breaks, if it breaks> — <the cue of the break>
Gaze stays on the task's target, focused and alive; natural blinking.
```

The labels (`SCENE DIRECTION`, `MOTIVE`, `GOAL`, `OBSTACLE`, `TACTIC`) stay in English uppercase like section headings; everything after them is written in Simplified Chinese, including the moment-to-moment lines and the gaze line (视线始终落在任务对象上，眼神聚焦、有神，自然眨眼). State the gaze line positively: naming the failure (frozen, glassy) can summon it.

## Continuity

Across continuity cuts the task, its progress, and any unfinished gesture carry over. A reaction shot inherits its trigger and the character's current point in the tactic. An authored time jump or montage may start a new state.

## Performance check

- the task was thought through for every performing character, and none plays the film's theme; the full `ACTING TASK` section is used only when this module calls for it, otherwise performance stays inline in one or two sentences per beat
- when the full section is used, scene direction, motive, goal, obstacle, and tactic are written for every performing character
- every character in the scene has a physical channel the camera can read
- eye-work is written as action at the partner, not as appearance
- each cue is caused by the task at that beat, sits at a weighted beat, and is readable at the shot size
- no emotion adjectives as instruction; no cue lists; no default tears or trembling
- no duplication between `ACTING TASK`, the shot blocks, and `AUDIO`; lines quoted exactly
- the gaze safety line is present when the full section is used, worded positively
- when the full section is used, `SCENE CONTEXT` does not restate the motives
