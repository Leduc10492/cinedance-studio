# Form A in detail: how the cinedance-scene build reads the acting fields

`scripts/acting_build.py` writes these fields from the compact acting spec (SKILL.md §10) and lints the rules; this page says how the video build prints them and what to give the builder. A FIX names the compact field to change: fix it there and build again, never by hand in the output.

## Where each field prints

| Field | Printed | Condition |
|---|---|---|
| `want`, `hides`, `tasks` | the head block (WHO PLAYS WHAT): each person's need, the task (tactic, eyes, inner, and `against` as "with … in the way": a noun phrase) and the `leak` at its second | 2.0: every person with a `want` has a task; there is no `plays` (a feeling pair never reaches the prompt) |
| `by` + `why` | the shot's acting cue: "@a plays to @b: at 21 s … (why)" | the actor in frame; always printed as the beat actor's act |
| `turn` | after `by`, at its second: "At 22 s … (cause)" | inside the beat |
| `leak` | at its second | its owner in frame, best in a shot of their own (F-LEAK) |
| `lands` | "It lands on @b: …" | the partner in frame |
| `listens` | "@b — … (wants)" | the listener in frame and silent in that shot (F-LISTEN); write it only when the shot sees their face or profile |
| `face` | before the act, as the held face of the shot | a held state, any frame that sees the face ("her eyes on him, her mouth closed after the last word"); a change of the mouth only in a close-up, one change at a time |
| `say[].how` | before the line, in its shot (the LINES block holds the words only) | — |
| `sfx` | the shot's sound line | — |
| `wants` | the cue | only when the beat has no `by` |
| `against` (in a beat) | nowhere | read by the checks; a task's `against` does print (above) |
| `people.<tag>.voice` | the pictures part, on the speaker's picture line, as written | 21.11: Form A carries it when the compact spec has a `voice`. It goes into the scene spec's `people` record by record, beside the record's other fields (never a second `people` key, never in place of a record); with a bible, the spec's `voice` wins for this clip (a scene `state` with its own `voice` still wins); an empty `voice` is left out. The language and the accent with its markers, the age, at most one timbre phrase; a damping word is A-DAMP here and CHECK S-VOICE there |

## Prop states

- Every act that changes a prop (sets down, hands over, unwraps, shuts, drops, pours, takes off) gets a row in the top-level `props`: `{"wet_plate": {"states": [["wet, in the suds", 0, 22, "in the sink"], ["wet, held out to him", 22, 28, "between @nadia and @owen"], ["wet, in the tea towel", 28, 30, "in @owen's hands"]]}}`. Each row: what it looks like, the clip seconds it holds, where it is. Without the row the build keeps the prop as it was and the act is lost.
- `where` names the hand ("in @owen's hands") or the place. A hand-over inside a shot: the row before the act names a place between the two ("between @nadia and @owen"), the row from the act's second names the taker's hand; a row in the giver's hand that runs into the taker's shot raises L21.
- A prop that must exist as a picture is a `thing` (name, tag, design, scale) in the spec or the bible.
- When the key look goes to a new thing, the running business ends first: the prop set down, with its row.

## Worn items taken off

The costume text is locked in every shot. An act that takes a worn item off (`by`, `turn.by`, `leak`, or a `do` clause with its second: "at 19s she pulls the cap off her head") ends that item's lock at its second. When the item also gets prop states, the worn row names no holder: `[["worn on her head", 0, 19, "worn on her head"], ["held", 19, 30, "in @adaeze's hand"]]`. A row such as "on @adaeze's head" or "on @ingrid's hands" is read as held and prints the item in her hand.

## Grab, struggle, release

Beat `type` `confront`, never `hit` (`hit` writes blows). Write the acts verbatim with seconds: the grip ("at 9s her right hand clamps around his left wrist"), two pulls with directions ("at 10.2s he wrenches toward the aisle; at 11.4s she leans back, her weight on her heels"), one thing of the place going over, then the release in its own beat at `medium` ("at 14s her hand opens and his wrist slides free").

## Timing

- Clip seconds from 0; the first story shot starts at 0 s (the scene engine's service opener is off by default; `opener: true` there carves a 1 s shot out of beat 1). Beat boundaries round to whole seconds, so plan beats in whole seconds. A beat with a line runs 4 s or more (5 s in the clip's last shot).
- The first act of a beat ≥1 s after its cut; nothing within 1 s of the next cut; the turn and the peak ≥1.5 s before it; nothing in the clip's last 1.5 s (A-CUT here; the engine's F-CUT moves the cut or the act).
- One person's events in a beat stay 0.6 s apart or more (A-TIME); one reaction per person per beat (A-REACT); two people's reactions ≥0.6 s apart (A-UNISON).
- A line starts ≥1 s after its cut and ends ~0.7 s before it; in the clip's last shot it ends ≥2 s before the end, or the build pulls it to the shot's start.
- Lines never overlap (A-ROOM). In a Form A build the scene engine keeps lines inside one shot ≥1 s apart: a cut-in (one or two words ending on a dash, SKILL.md §7) starts 1 s after the line it cuts, which ends on a dash too.

## Order and ownership

- The build prints `by` first, then `turn`, `leak`, `lands` and `listens` by second. Put the earliest event in `by`, the later act in `turn.by`, the tell in `leak`. Example: her eyes drop to the plate in `by` at 21 s, the plate held out in `turn` at 22.6 s.
- `by` is always the beat actor's act. The partner's answer is `lands`, or a new beat with the partner as `who`.
- One event is one field; when the tell is also the main act, move `hides` to the other person or give the tell its own second.
- A laugh ladder across fields (only when the brief has a laugh), in a close-up that sees the face: the first steps in `by` (one mouth corner lifts and is pressed back; the eyes give way), the break in `turn.by` (one loud bark of a laugh, the shoulders jump), the catch in `leak`, the sounds in `sfx`, the exit in `do` or the next beat. Laugh words only in that beat; smile words in no beat (A-SMILE). A hand or a prop at the mouth comes 1 s after the laugh or not at all (A-HIDE).
- A `react` prints where it fits: the beat's own person with no `by` → `by`; the partner (`to`) with no `lands` → `lands`; otherwise a `leak` with its owner. A beat holds one leak: a `react` that lands there and a `leak` collide (A-REACT); a tell whose beat already holds a reaction moves to the nearest free beat (NOTE A-TELL).

## Faces and frames

- 2.1: the builder never adds a `medium`; force one only where the acting needs it (a turn made with the hands or a prop, with `"angle": "three_quarter"` or `"ots"` so the face stays in view). The peak plays `"close"` or `"tight"`: with no size anywhere the builder writes `{"size": "close", "angle": "three_quarter"}` into Form A (NOTE A-SIZE). 30 % of the shots or more chest-up or closer (A-CLOSE). Elsewhere leave the size out (`force` with only `setup` or `angle`): the engine picks it.
- 2.1: the camera, its moves, the thirds of the frame and where people stand at a second are the engine's (handheld and alive by default there); Form A carries none of them and never asks the frame to hold.
- A quiet turn or acceptance: `type` `talk` or `intimate`; `reveal` leans to low and wide angles.
- When the last beat is a reaction shot, write `end` about that person only, or F-SEEN asks for a wider last shot.

- 2.0 (A-FRAME): every timed face event (the eyes, brows, lids, a blink, a swallow) needs a beat sized chest-up or closer; the mouth, lips, jaw, chin and an upward look need a close-up; never on a back. The size is read from `force.size`, else from the size word in the Form B `shot` heading; with neither, A-FRAME asks for one. On the turn and the peak a right size with no angle gets the angle of the `shot` heading, else three-quarter (NOTE; 2.0 stopped it with FIX A-SIZE while this page said NOTE); a size outside the wanted ones forced with no angle stays as the director's frame, with a NOTE.
- Force the frame on every beat that carries the turn, the peak, a face event or a key reaction: the turn and the peak `{"size": "close", "angle": "three_quarter"}` (the peak `"close"` or `"tight"` only), other face beats `"chest"`, or `"angle": "ots"` onto the face; a hand or prop beat `"medium"` or `"chest"` with a face angle. Without it the solver may pick a wide, a profile two-shot, an insert or a steep low angle, where the acting is lost (a low angle indoors also prints an open sky).
- A hand tell: `{"size": "medium"}`; a hand alone: `"insert"`, never for the turn. In an insert the person is out of frame, so the hand act goes in `do`.
- After each key line, a reaction beat: `type` "listen", `who` the listener, `to` the speaker, `by` one held reaction about 1 s after the cut (and 1 s or more before the next), the same chest-up three-quarter force. With its own `by` a listen beat needs no line; with neither a `by` nor the partner's line in it, F-LISTEN asks for one; a listen beat whose `who` speaks plays as `talk`. Or `"over": "@listener"` on the line, once the speaker has been seen saying an earlier line (the build adds an F-SEEN advice).
- A listening act needs the listener's face or profile: force a set-up that sees both (check the shot table's views), or leave `listens` out and give the reaction its own beat. A listener seen from behind gets no `listens`. `listens` prints only while the partner speaks a line in the same beat and the listener is in frame; in a beat with no partner line it prints nothing, so give that reaction its own beat.
- No face gets two shots in a row from the same set-up (B-REPEAT: the model cuts to the reverse): plan the set-ups per face and force them.
- Seated people need `"pose": "sits"` in `blocking.start` or the move, or they print standing.
- Place people so the face that carries the turn faces the place's set-ups.

## The Chinese side (the default build)

The scene engine builds Chinese unless the user asks for `--lang en` (this builder's own Form B is English unless you pass `--lang zh`; a NOTE A-LANG lists the fields with no Chinese side); neither can translate, so a field with English only prints in English inside the Chinese prompt (CHECK F-LANG). Write both sides of every free-text field.

| Field | Shape |
|---|---|
| `want`, `hides`, `task.*`, `voice` | `{"@a": {"en": "…", "zh": "…"}}` or `["en", "zh"]` |
| beat `do`, `by`, `why`, `wants`, `against`, `lands`, `face`, `sfx`, `end` | `{"en": "…", "zh": "…"}` |
| `leak` | `{"en", "zh"}`; for someone other than the beat actor `{"who": "@b", "en": "…", "zh": "…"}`, its first pronoun turned into the owner's @tag by the builder ("at 13.5s @b's hand …", "13.5秒时 @b 的手…") |
| `turn.cause`, `turn.by`, `listens.wants`, `listens.by`, `say[].how` | `{"en": "…", "zh": "…"}` |
| prop state rows | `[{"en": "dry, set down", "zh": "擦干了，放下了"}, 6.5, 30, {"en": "on the counter", "zh": "在台面上"}]` |
| `say[].line`, `who`, `to`, `thing`, `t`, `key`, `peak`, `force` | one value, as written: the line stays in its own language |

How to write the `zh`:
- Natural Chinese written for the moment, not word for word: the same act, the same body part, the same thing, the same second; short clauses joined by "，" and "；".
- A second at the start: `"at 21s her eyes close once"` → `"21秒时她慢慢闭上一次眼睛"`; inside `do`: `"…； 9.9秒时 @owen 的双手松开台面边缘"`. Decimals as in `en`.
- Every @tag exactly as in `en`, with a space after it (`@nadia 背对着 @owen ，…`); `"her back to @x"` → `"背对着 @x"`.
- `want` and `wants` open with 想 (`"想让他自己把话全说出来"`); the build prints 想要 before it. `hides` is the fact itself (`"她周一就发现了那封银行来信"`). A cause is a short third-person clause (`"他在拖延开口"`).
- A `pair` ("X over Y", `用X压住Y`) is a note for you in 2.0: it is never printed, so it needs no Chinese side.
- A delivery: the speech act + one live colour + the cause or the business + one vocal shape (`"疲惫地对着她的背承认，最后一个词往下落"`, `"一边倒酒一边温暖地请他，最后一个词往下落"`). Colours: 温暖地, 尖锐地, 疲惫地, 干脆地, 急切地, 紧张地. 欢快地, 俏皮地 and 逗 draw smiles; 轻快地, 温和地 and 直白地 come out flat. Volume when needed: "用全力喊出来", "压到耳语".
- Damping words, in a delivery and in a bible `voice` alike: 轻声, 低声, 小声, 很轻, 平平, 平静, 平稳, 平淡, 缓慢, 慢慢, 冷冷, 冷淡, 干巴巴, 淡淡, 一字一顿, 字字, 每个字, 从不抬高. A Chinese voice line: the language and the accent with its markers, the age, at most one timbre phrase: `"普通话，北京口音，儿化音明显，四十五岁上下，略带沙哑"`.
- Positive in Chinese too: write what is there (`"她照常洗着"`), with no 不, 没, 别, 无 for an absence (words where they mean no absence pass: 没关系, 无所谓, 完美无缺, 不安, 面无表情, 没命, 无名指, 未婚夫, 特别, 道别; 2.1: the pin, 别针, and pinning, 把徽章别在胸前, 别着一枚胸针); no 像, 好像, 仿佛, 似的 (similes); no 我 or 我们 in an acting field; no 微笑, 笑容, 笑意, 咧嘴 anywhere and no 笑 outside the laugh beat; no wet or light word at 眼 or 眼睑 (湿, 泪光, 闪, 亮, 发光); 泪 only in the peak beat (2.1; 2.0: the tear beat's `by`), and wet words at 眼 pass there too.
- Common characters: the build swaps a rare one and reports it (F-ZH-CHAR): 眼皮 for 眼睑, 下巴 for 下颌, 握 for 攥, 叠 for 摞.
- A worn row names no holder on either side: `{"en": "worn on her head", "zh": "戴在头上"}`.

## Words the build rewrites or flags

- Negations in any field, `want`, `why`, `hides` and `wants` included: "without", "nothing", "nobody", "not", "cannot", "never" (A-WORD here). The scene engine also flags "as long as", "as much as", "silence", "quiet" (F-NEG). Write what is there.
- "like a", "as if": cut as similes. Light words in `do` are rewritten.
- Wet or light words within a few words of "eyes" or "lids", even about a thing ("the wet plate … his eyes"): F-WETEYE, F-IRIS.
- "tear" anywhere but `by` on a tear beat: F-WETEYE. Write the tear in `by`, the chin and the lids before it in `do`. 2.1: this builder lets tears, wet eyes and a sob through in the peak beat only (the open peak); the engine's F-WETEYE is the scene skill's rule: read its build.
- "sob" in an acting field: F-WETEYE. A sob goes only in `sfx`; in the acting fields write the breath catching and the chin. 2.1: this builder lets a sob through in the peak beat's acts (the open peak); the engine's F-WETEYE may still flag it.
- Smile words in any field (2.0: A-SMILE here; the engine's F-SMILE); laugh words outside the laugh beat.
- Feeling labels in any acting field, `hides` and `why` included ("sad", "guilty", "scared", "afraid", "tense", "menacing", "emotional", "dramatic", "jaw set"…): A-LIT. `hides` is a fact.
- Method words in any field (want, wants, tactic, task, "a beat", "a beat later"; 任务, 战术, 节拍, 一拍): A-METHOD. The spec's keys are fine; their text is not.
- The word "blink" more than once in the scene (en and zh counted apart): A-BLINK.
- Two or more intensity words on the peak: F-STACK.
- Hand verbs on a prop in a close shot ("lifts the CV", "lowers the cup") raise F-SEEN; "brings … up", "comes down" pass.
- A spot whose words start with "behind …" hides the person behind that mark.
- The bible's voice prints as written: a damping word there ("low, even and dry") reaches every line; rewrite it to the language, the accent with its markers and the age (SKILL.md §7).
- F-STATE also fires on a lift that changes nothing ("lifts the rod a hand's width"); give it a one-row state or write the act without a prop-change verb.

## Codes to clear at the source

F-TASK, F-TO, F-LISTEN, F-LEAK, F-SEEN, F-STACK, F-WETEYE, F-IRIS, F-HIDE, F-SMILE, F-RELEASE, F-NEG, F-SCAR, B-FACEBACK, B-NOSETUP, and any QUESTION ("What happens in beat N?" means that beat has no `do`).

## Builder codes (2.0)

FIX (exit 2):
- A-COLOUR: one live colour per delivery (warmly, sharply, wearily, briskly, urgently, nervously), zh matching; no flat (lightly, gently, plainly) or smile-drawing (brightly, cheerfully, teasingly) colour; at most 14 words.
- A-SHAPE: one vocal shape per delivery, en and zh.
- A-DAMP: a damping word in a delivery's act, colour or shape, a bare damping word as its own segment ("urgently, slowly, …"), one beside "voice", "tone" or "delivery" ("slow, weighted delivery"), or in a bible voice; business such as "her hands flat on the counter" passes.
- A-HIDE: a laugh behind a hand or a prop at the mouth within 1 s.
- A-ROOM: a line beat under 4 s (5 s last), a line under 1 s after its cut, no room for its window and the clear time after, or two lines whose windows overlap (2.0).
- A-PEAK: one peak per scene; `key` within 0.5 s of the peak act's second.
- A-FACE: wet or light words at the eyes (also across up to five words: "a wet shine rises along the lower lids"), tears outside the peak beat (2.1; 2.0: outside the tear beat's `by`), a sob outside `sfx`, a size in millimetres (2.0). The peak beat plays open: wet words, tears, a sob and "bursts into tears" pass there (2.1).
- A-SMILE (2.0): smile, grin, smirk anywhere; laugh words outside the laugh beat.
- A-LIT: a literal stock face ("eyes widen", "gasps", "shocked", "the brows jump", "the lids peel back", a flash "for a quarter-second") or a feeling label (2.0 list) in any acting field, `hides`, `why`, `note`, a `voice` and a prop row included; the line's own words and the delivery colours pass.
- A-METHOD (2.0): want, tactic, task or "a beat" in a field that prints.
- A-UNISON: "everyone turns", "in unison", "turn together"; two people's reactions in a beat under 0.6 s apart.
- A-REACT (2.0): one person reacting twice in a beat (`react`, `lands`, `listens`); a `react` and a `leak` that collide.
- A-TASK (2.0): a person with a `want` and no `task` with `tactic` and `eyes`.
- A-FRAME (2.0): a face event outside a chest-up or closer shot that sees the face (the mouth and an upward look: close only).
- A-CUT (2.0): an event within 1 s of a cut, a turn or peak within 1.5 s, anything in the clip's last 1.5 s.
- A-BLINK (2.0): the word "blink" more than once.
- A-SIZE: the peak close-up or extreme close-up with a face angle (2.1); the turn chest-up or close with a face angle, a turn made with the hands or a prop medium or closer; key lines chest-up or close.
- A-CLOSE (2.1): in a scene of 3 shots or more, fewer than 30 % chest-up or closer (a NOTE when the fight skill owns the frames).
- A-LISTEN: a reaction per line (not for a monologue, a phone, a crowd, a hearer asleep).
- A-TELL: a tell per hidden fact.
- A-TIME: an act outside its beat or under 1 s after its cut; a turn with no second; one person's events under 0.6 s apart (2.0).
- A-WORD: negations, similes, first person, the film's own camera or crew, an ellipsis in an acting field.
- A-LANG: en and zh sides that differ in seconds or @tags, or a side in the wrong script.
- A-PROP: a worn row naming the wearer.

NOTE (never blocks): A-TONE (2.1: a reaction that holds the body still, "goes still", "freezes", 定住, in a live scene), A-EDGE (21.11: a frame word in an acting field, "off frame", "frame left", "the right edge of the frame", 画面外, 2.1 also "a third of the frame", 三分之一处: the scene engine writes the frame and the sides; name the person or thing the eyes go to and where it is in the place; a door or window frame passes), A-AGAINST (a task's `against` that reads as a sentence: the scene engine prints "with {against} in the way" and gives CHECK F-AGAINST; the same test), fight beats (a `hit` beat's `do`, `by`, `why`, `force`: the fight skill owns them, so A-SIZE, A-FRAME, A-TIME, A-CUT and word checks there print as NOTE), A-LINE (a script line over 8 words, with an ellipsis, or over two sentences), A-PAIR (a pair is never printed), A-HANDS (a tactic with no hand or prop business), A-TELL (a tell moved), A-SIZE and A-FRAME on a size forced with no angle, A-DIRECTION (the scene direction or the speaker's task pulls against a line's colour: "keeps it light" with sharply or urgently, "presses him" with wearily), A-VOICE (more than one crack in the scene; one speaker's two lines in a row with the same shape), A-DENSITY (more than two events of one person in a shot; a close-up held 5 s or more can carry three).
