---
name: cinedance-acting
description: CineDance Studio · 处理 CineDance 场景和手写稿中的人物或动物表演、说听反应与视线。调用 acting_build.py 输出 Form A 或 Form B。
---

# cinedance-acting

## 从人物设定接入

新旧镜头先看现有角色的静止基线、重心、习惯动作和已确认的当前压力。若有 cinedance-character 的 handoff，仅把可见且适合这个景别的变化放进原有节拍。一个动作可以在压力下停住、做完或缩小。没有剧情依据不重复习惯、不增加反应、台词与镜头。身份、衣服和空间光向继续跟批准资产，选角照站姿和棚光不参与表演。

## 快速模式的表演

对白同时处理说话人目的、声音落点和听者的可见错拍反应。犹豫、压抑、停顿等转成一处有因果的动作或目光。保持原词和原语种。接触中说话时与 cinedance-fight 同时使用。快速模式由同插件 cinedance-direct/scripts/quick.py 经 g40 和 acting_pass 调用 acting_build.build，把 Form A 实际结果交给提示词和动作卡。手写稿也要核对，不能用 acting: hand 代替表演构建记录。

Method for building acting direction that makes AI-generated actors read ALIVE — because the mind behind the face is given real work, not choreography.

**These definitions are Tigran's and are authoritative. Apply exactly as written. Never replace them with textbook Stanislavski summaries.**

---

## Core principle

An acting task is when the character is **INVESTED in his/her tactic of reaching the goal.**

- It is NOT a description of external behavior ("eyes flick," "brows lift," "he looks sad") — that is playing the result, and it produces dead faces.
- It is NOT necessarily physical action. The tactic can live entirely **in the eyes**: a different look when someone humiliates vs. begs; a person arguing from conviction constantly checks BOTH eyes of the partner, hunting for a sparkle of trust, registering whether the partner is interested or drifting — and adjusts to what he finds.
- The eye movement IS the doing. Aliveness = the mind visibly working on the task, moment to moment.
- Never fix dead eyes with lighting tricks (catchlights etc.). Fix them by giving the eyes a task.

## The ladder (work strictly in this order)

### 0. Read the WHOLE scene dialogue first
Never build a task from one line. The task lives across the entire exchange — where it holds, where it breaks. Check every line of every character before directing any of them.

### 1. Goal of the SCENE — one shared direction
The scene has ONE goal: a single direction ALL characters play toward, usually unspoken — a mutual silent agreement about how this time will be lived.
Example (mother packs son's suitcase, army in an hour): the goal of the scene is **make it painless — hide the feeling, don't leave each other with pain or sorrow, never lose the positiveness.** It belongs to both at once.
The scene goal is NOT the film's dramaturgic function (the reveal, the theme). Characters never know or play the film's purposes — those are accomplished THROUGH them, as a byproduct.

### 1a. The ENDING names the event
Always look at how the scene ENDS before naming its event. The last line/beat is the key you read the whole scene backward through. Watch for the double-meaning last line — spoken about one thing, meant about another ("Poor bastard. Just can't forgive himself" — said looking at the patient, meant about himself).

### 1b. ALL in one event
The event must contain EVERY character in the scene — including silent or unconscious ones — as participants or mirrors of the same process. If a character stands outside the named event, the event is named wrong.
Approved example — ONEIRIC Scene 11: event = **"The search for self-forgiveness"** — an initiation into living with the unforgivable. Two compromised men over a third who is literally wired into his own unforgivable day. Alfred can't forgive himself in the dream; the medic can't forgive himself at the bedside (his care for the patient is his penance — he came to earn forgiveness); the doctor stopped trying long ago (his "carelessness" is post-hope scar tissue — he watches the young medic, curious whether THIS one finds the way out of the betrayed conscience he never found). Three mirrors of one sentence; the medic's last line names all three men at once without knowing it. The surface — "routine rounds" — is only the terrain the event moves through, not the event.

### 1c. The PHYSICAL ACTION is the channel
The surface activity of the scene (the "terrain" — e.g., routine rounds; packing a suitcase) stays as the PHYSICAL ACTION, and each character pursues the event THROUGH it — each via his own distinct, visible physical behavior. The invisible task must have a physical channel the camera can read.
Approved example — Scene 11, event "the search for self-forgiveness," physical action "routine rounds":
- **Alfie** — through REMEMBERING: wired into reliving the day (REM under closed lids, the tear).
- **Doctor** — through OBLIGATED ACTIONS DONE RIGHT: writing correct metrics, on time, precisely, maybe double-checking an entry — visually clear that he keeps himself a doctor through flawless procedure; doing everything correctly is what remains of his doctorhood.
- **Medic** — through CARING: patient-care gestures beyond the checklist (checking the man, not the chart).
Rule: give every character in the scene his own physical channel for the same event — different behaviors, one event, one terrain.

### 2. Each character's MOTIVE — different fuel, same direction
Every character pushes along the same scene direction, but each **for his own reason**. The son keeps it painless *for mom*; the mother *out of superstition* (no tears before a journey — bad omen). Same vector, different fuel — the fuel is what makes each performance distinct while the scene reads unified.
Motives can be alternative hypotheses; the director picks. (Lab medic keeping it routine: because he fears looking green in front of the senior — OR because routine professionalism is his way of not betraying his Hippocratic oath, of keeping his humanity inside a place that already compromised him. Same direction; completely different color; choose.)
Given circumstances constrain motives: a man who took the job at an experimental convict lab is ALREADY compromised — he cannot play a moral innocent.

### 3. Each character's GOAL — the personal fight
Born from the motive: what this person is fighting for himself inside the scene. Ordinary, personal, playable. Never the same words as the scene goal, never the theme.

### 4. OBSTACLE — what presses against the direction
The thing threatening to break the scene's line (the real feeling pressing to surface; the case too horrifying to stay routine). One crack and the shared goal collapses. This pressure is what the audience actually feels — precisely because nobody plays it; everyone plays keeping it out.

### 5. TACTIC — the acting task proper
The invested, moment-to-moment pursuit, written as what the character is DOING to the partner — with the eye-work named as purposeful action:
- checking both of the partner's eyes for a sparkle of trust
- registering after each point: did it land? interested or about to smirk?
- stealing looks and snapping back before being caught
- measuring the partner, memorizing him, comparing what I feel with what he shows
Beats are keyed to the actual dialogue words. Where the script demands it, mark the point where a character's fuel runs out and the line breaks (the medic's "...Poor bastard," under his breath — the break IS the delivery of the scene).

## Encoding the task: Higgsfield's acting director

The task is worked out by the ladder above; it is written down with Higgsfield's acting director (bundled here: `references/director.md`, builder `scripts/acting_build.py`, examples in `examples/`, opened one at a time when a field's form is unclear). Its fields carry the ladder almost one to one:

| This method | Director field | Note |
|---|---|---|
| Scene direction (shared, unspoken) | top `direction` | one sentence, the same for everyone |
| Goal | `people.@a.want` | what they need from the partner, a verb at the partner |
| Obstacle | `task.against` | a noun phrase, never a sentence |
| Tactic, with its physical channel (1c) | `task.tactic` | with the hands, on a thing or a touch, the whole scene |
| Eye-work as purposeful action | `task.eyes` | a job for the eyes: checking both of his eyes, stealing a look at her hands |
| Motive (the fuel) | `task.inner` | one unsaid thought, third person; prints as the cause |
| The feeling pressing to surface | `hides` + `tell` | a fact kept back, and one timed tell that holds |
| Moment to moment, keyed to the lines | beats: `by` (act at a second), `why` (cause), `react`, `listens` | a reaction breaks the work off; listeners have a task too |
| Where the fuel runs out / the line breaks | `turn` and the one `peak` | the peak's first verb is the one that plays |
| A held, restrained scene | top `tone: "quiet"` | the held half-second stop; the default `live` lets the body answer |

Then, for a `cinedance-scene` spec (CineDance 1.2.1): write the acting as the scene's acting file `<id>.acting.json` (the compact spec without the scene's own fields: type, who, to, t, thing, peak, key, do, end and force stay in the scene spec; `beats` one entry per scene beat) and give the scene spec `"acting": "<id>.acting.json"`; the scene build runs this builder and merges Form A itself. `python3 -I scripts/acting_build.py scene.json --check` still works on a full compact spec. For a prompt written by hand, `--form b`. Exit 2 lists FIXES: change the compact spec, never the output. Open `references/director.md` by section, for the field you are writing: §2 task (want, against, tactic, eyes, inner), §3 acts, reactions, turn, peak, §4 sizing to the shot, §5 face, §6 hands, §7 lines and voice (act, colour, cause, shape), §8 laughter, §9 listening, §11 what renders badly. The other files of `references/` are opened only on their condition: `vocabulary.md` when a FIX names a banned word and you need its replacement; `form_a.md` when the built Form A has to be read field by field; one `example_*.md` when a scene of that kind (comedy, confession, grief, threat) is written for the first time. `changelog.md` is not read during a job.

Where the two differ, the task comes first: never let a business or a tell stand in for a missing want. The director's encoding rules (seconds, causes, shot sizes, the banned feeling, smile and method words) decide how it is written.

## Two or more people

A duo is built on contrast: each character carries a plus and a minus, mirrored against the partner, with one essential axis the audience reads; both still push the same scene direction, and the contrast leaks out through the tactics and the eyes. The rules, the approved lab pair and a worked scene (mother and son, the suitcase) are in `references/duos.md`: open it when the scene has two or more people with wants toward each other (a person and an animal, or two animals, do not need it).

## Common failures to catch

- Task built from one line instead of the whole dialogue → re-read the scene first.
- The film's reveal/theme assigned to a character as his task → characters never play the film's purposes.
- Scene goal confused with character goal → scene goal is the shared direction; character goals are personal and differ.
- Motive ignores given circumstances (playing innocence while already complicit) → re-derive motive.
- Prescribed eye/face choreography instead of eye-work as purposeful action → rewrite as verbs at the partner.
- Emotion adjectives as direction → replace with the task that produces the emotion.

## Terms: this skill works at the performance level

`cinedance-story` uses the words Goal, Obstacle, and Tactic for the plot: what the hero fights for across scenes, the circumstance that jeopardizes it, and the move it forces. Here the same words describe one scene's performance: the shared scene direction, each character's personal fight, what presses against the direction, and what the character does to the partner moment to moment. Each skill's definitions govern only its own output. When both are in play, say "story goal / story obstacle / story tactic" and "acting goal / acting obstacle / acting tactic", and never copy one into the other's slot. The usual link: the story tactic is the terrain, the physical action the scene moves through; the acting task is how each character lives inside it.

## Inside CineDance Studio

**Intent first (1.2.5).** Under `rewrite: "advise"` (the scene engine's default) this builder's FIXes do not stop a scene build: Form A is built from the acting file as written and each FIX comes back as an `ADVICE A-…` line. Only A-LINE and A-LANG still stop it (the builder could not read the field). So: an act, a word or a frame the user asked for ("she turns back smiling", a peak in a medium, two blinks, a first-person thought) is written as the user gave it; the advice goes to the user in one line when the risk is real. The rules still apply in full to words you invent yourself. Run alone (`acting_build.py file.json`), the builder reads the same switch (1.2.6): `rewrite` in the acting file, else `SCENE_REWRITE`, else the scene engine's default. Under `advise` it prints each rule as `ADVICE A-…` on stderr, writes Form A and Form B as the file says and exits 0; A-LINE and A-LANG still stop it. `"rewrite": "fix"` gives the shipped behaviour (exit 2, nothing written).

**When this skill is loaded.** Whenever a clip has dialogue, an emotional turn, listening, a reaction that has to read, or a person or animal the camera holds on, whoever writes the prompt and whether or not the user asked for acting. From `cinedance-direct` (D3) or any `cinedance-scene` spec: work the ladder, write the acting file, name it in the scene spec's `acting`, build the scene (the build runs the builder; acting written by hand in the scene spec stops it, A-HAND). Contrast pairing and the event decide each character's want, tactic and channel; they are not printed.

**For a prompt written by hand** (`cinedance-compiler` § Faithful path): work the ladder for the shots that carry performance and write the result into those shots' paragraphs, with `--form b` or directly as acts at seconds with their causes. Written directly, `references/director.md` is opened only for a part you cannot settle from this file (§8 for a laugh, §9 for listening). The user's shots, their order and their acts stay; the method fills in what the eyes and the hands do.

**An animal, a drawn or animated character, a wordless piece:** the want toward the partner and the eye-work apply as they are. The encoding rules written for filmed people who talk (a close peak, a hand business, blink counts, banned smile words) are advice there.

**A beat with blows, grabs or a struggle:** `cinedance-fight` designs the exchange first; its `--acting-stub` then comes here for the faces between the contacts.

**What prints is visible.** The ladder's language (a sparkle of trust, the fuel, the unsaid thought) is analysis for you. The fields that reach the prompt carry acts, looks and causes a camera can see, in positive words (`cinedance-compiler/references/direct-words.md` when a phrase is hard to turn).
