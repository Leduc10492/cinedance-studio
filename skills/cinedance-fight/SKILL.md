---
name: cinedance-fight
description: CineDance Studio · 处理 CineDance 分镜中的打斗、追逐接触或其他肢体对抗，用动作库和 fight_build.py 编排影视动作卡及镜头衔接。
---

# cinedance-fight v3.1

## 快速模式的动作卡

识别交手双方、接触点、发生时刻、受力结果和下一镜衔接。对白和听者反应同时交给 cinedance-acting。快速模式沿用同插件 cinedance-direct/references/quick.md，通过 fight_build.build 逐卡合入表演，保留用户的镜次、动作、输赢与台词。台词里出现“打架”不等于画面有接触。复杂多次交换、特定技法、武器与道具状态按下文原生动作卡处理，不得压成单次接触。只修订一段打戏时保留其他段落。

Two layers, one fight:

1. **The engine (Higgsfield fight choreography 1.6.2, bundled: `references/cards.md`, scripts `scripts/fight_build.py` and `scripts/moves.py`, moves in `references/moves/`).** Every fight is designed on exchange cards: one shot of 2–3 s, one or two events, each blow one limb on one path into one target at one second, the reaction following the blow's direction and weight, the feet and the distance written, close on the contact, full for a kick or a fall; bursts, a pause, one long struggle; bodies driven into the place. The builder resolves every move code and writes the beats for a `cinedance-scene` spec (Form A). Paragraphs for a hand-written prompt (Form B) are written by you from the cards, by `references/cards.md` §7; there is no script for them. Read `references/cards.md` §3, §4 and §4b before the first card of a session, and its other sections on their condition: §1 when the brief is thin, §2 when picking move codes, §5 for a weapon, §6 for a `cinedance-scene` spec (Form A; `references/cards-form_a.md` only for a field §6 does not settle), §7 for a prompt written by hand (Form B), §9 with `references/cards-reference_video.md` when the user gives a reference video, §10 before delivery of a Form A build. `references/cards-examples.md` is opened when a first card will not pass `--check`.
2. **The knowledge base (CineDance, below).** For Jeet Kune Do and Wing Chun it decides what is authentic: stance by body geometry, interception rather than block-then-counter, non-telegraphed strikes, kicks below the belt, broken rhythm, the economy of one exchange. Pick the move codes from the engine's `jkd` and `wing_chun` styles (`python3 -I scripts/moves.py list JKD`), and check every card against the authenticity checklist below and the digests of `references/sources/` that the routing line below names for this fight. Where the user's sources disagree with an engine entry, the sources win: say so and adjust the card's words.

Workflow: intake (who fights whom, who wins, styles, length, place, register) → cards (`references/cards.md` §3) → `fight_build.py fight.cards.json --check` until clean → with acting, `--acting-stub`, then `cinedance-acting`, then `--acting` (§6) → `fight_build.py --out scene.json` → build with `cinedance-scene`. All words that reach the prompt end up in Chinese through the engine; martial-arts terms stay out of the prompt body.

## Inside CineDance

- **When this skill is loaded.** Whenever a clip has bodies in forceful contact, whoever writes the prompt and whether or not the user asked for choreography: from `cinedance-direct` (D3; the cards build beats for the `cinedance-scene` spec, Form A) or from `cinedance-compiler`'s faithful path (Form B: `references/cards.md` §7; its sentences go inside the user's own shot paragraphs in the compiler's order, and §7's head blocks such as `CAMERA —` are left out).
- **Two cases, decided by what the user gave.**
  - *The user only says that they fight* ("他们打起来了", "两个人扭打", "猫把另一只拍下去"): the choreography is yours to design with this skill, in full: who attacks whom at which second, limb, path, target, the body's answer, the distance, the shot for each exchange, the place they are driven into. The skill's rules (2 to 3 seconds a shot, one or two events each, the peak close, the handheld camera) are then your working rules. Design inside what the user did fix: the clip's length, the number of shots if given, who wins, how it ends.
  - *The user designed it* (their shots, their beats, their camera): who hits whom, in what order, who wins and how it ends go on the cards as given, with the shot lengths, sizes and camera they chose. Where one of the builder's rules disagrees, the design stays and the rule is named in the delivery note.
- **What the builder does with a disagreement** (`rewrite: "advise"`, the plugin's default): a rule of taste prints as `ADVICE K-…` and the spec is written with the design as it stands: K-SHOT, K-EVENTS, K-CUTS, K-SIZE, K-FRAME, K-PEAK, K-ANGLE, K-CAMERA, K-TEMPO, K-TASK, K-REACT, K-OPEN, K-FALL, K-ENV (the stunt quota), K-WORLD, K-GRAB (a blow word in a grab), the timing windows of K-WINDOW, and K-WORD. K-WORD (a negation, a simile, a camera noun in a card) is wording: rewrite that phrase as what is seen and build again. The build still stops (`FIX`, exit 2) on what it cannot read (K-CODE, K-LANG, K-TARGET, K-DEFAULT, a missing second, cards that do not sum to `dur`) and on the stage rules (K-ADULT, K-STAGE, K-NAME, a weapon's `power`). `rewrite: "fix"` in the cards, or `SCENE_REWRITE=fix`, makes every rule a FIX as shipped.
- **Animals and drawn characters.** A fighter whose people record says `"kind": "animal"` has no age rule. The move library is human: give each blow its own `do` (and `reaction`) with no `code`, or write Form B by hand. A drawn or painted project keeps its own camera: say so on the cards (`force`), and read K-CAMERA as advice.
- **The faces between the contacts** are `cinedance-acting` (`--acting-stub`, then `--acting`). **The things bodies are driven into** come from the location card and its plan (`cinedance-location`).
- **What prints is visible:** each contact as limb, path, target and the body's answer, in positive words; no style names and no prohibitions in the prompt body (the checklist below says the same for the two styles).

## Knowledge base

| File | When to read it |
|---|---|
| `references/jkd-core.md` | Whenever a fighter uses Jeet Kune Do or Wing Chun: principles, stance, footwork, ranges, and the five ways of attack. |
| `references/moves-catalog.md` | Read FIRST when the user names specific moves, such as pak sao, stop-kick, or a lop sao pull: a movement dictionary with aliases, Chinese snippets, and reactions. Resolution rules are at the bottom of the file. |
| `references/styles/wing-chun.md` | When the user specifies Wing Chun or Ip Man: a second fighting style with a frontal stance, sticky contact, chain punches, its own FIGHT STYLE LOCK, and a checklist. Both styles can coexist in one scene as a clash of schools. |
| `references/techniques.md` | To choose specific strikes and interceptions: names, mechanics, and recognizable visual features for prompts. |
| `references/choreography-patterns.md` | Ready-made beat patterns (interception, two-on-one, knife, trap combination) and rules for translating them into prompt language. |
| `references/sources/` | Digests of the user's materials: books, tutorials, and fight analyses. Read INDEX.md, then the relevant digests. |

Quick routing through sources/: mature JKD choreography → 01 (primary), 05 (counters/feints), and 07 (advanced combinations); self-defense, holds, and weapons → 06; a master's behavior and face on camera → 02; detailed stance and footwork → 03 and 04; young-fighter or traditional-school scenes → 08; movement DYNAMICS, timing, drills, and training scenes → 09 (video; contains routing to complete analyses in video/<ID>.md).

For a fight in Jeet Kune Do or Wing Chun, read `references/jkd-core.md` and `references/choreography-patterns.md` before the first card. Any other fight between people (boxing, a street scuffle, swords) needs neither: the cards and the move library are enough. Animals, or a single untrained shove or swat, have no move code and no style: take from `cards.md` only §3 (the card: who, which limb, its path, the target, the second of contact, the reaction by direction and weight, the feet and the floor) and the contact rules of §4, and skip §2, §4b and §10. Digests in `sources/` take precedence over the basic reference files because they reflect the user's view of the style.

## Authenticity checklist before delivery (Jeet Kune Do and Wing Chun)

For these two styles only. Where the user's own choreography says otherwise, theirs is kept and the item is said to them as advice.

- Define the stance through BODY GEOMETRY in the opening shot (snippet S1), not a term: the model does not know bai-jong.
- Include at least one stop-hit/interception: the style's defining logic is intercepting, rather than blocking and then countering.
- Keep kicks below the waist using the positive constraint 「全程所有踢击都在腰带高度以下」.
- Express strikes without windup positively: 「肢体第一个看得见的动作就是出击本身，从护架上双手原本停着的位置直接打出」.
- Use broken rhythm: explosion → complete stillness → explosion. Write stillness as a state (S3).
- Be economical: one exchange per card, 2–3 seconds, one or two contacts.
- Bodies driven into the place (the stunt layer, `references/cards-stunt.md`).
- For every strike, specify the limb, trajectory, target, and the physics of the opponent's reaction.
- Keep martial-arts terminology and prohibitions out of the prompt body (named = summoned).
- Write the fight style lock once, in the zh side of the first card's words (wording in moves-catalog.md, or the Wing Chun version in styles/wing-chun.md). It is not repeated.
- Give every card's free text both sides (`[en, zh]`); the Chinese snippets of moves-catalog.md go into the zh side. Confirm the Chinese build has no English sentence left.

## INGEST protocol: expanding the knowledge base

When the user supplies a book, manual, video tutorial, or fight analysis:

1. Extract techniques, principles, combinations, timing, common errors, and visual details: how the movement looks on camera.
2. Write a structured digest to `references/sources/NN-short-name.md`, where NN is the sequence number. Include the source, key techniques, effects on choreography, and useful quoted formulations.
3. Update `references/sources/INDEX.md`, using one entry per source.
4. If the material changes basic rules such as stance, the checklist, or patterns, update the relevant reference file and raise the version in the skill heading. Any new prompt snippet is written in Simplified Chinese.
5. Show the user the changes and repackage the plugin.

When a supplied source conflicts with the existing knowledge base, the user's source takes precedence. Record the conflict in its digest.

## Example: translating a beat into a prompt sentence

Weak (generic): 「主角用武术动作击退了进攻者」

Strong (geometry, with no terminology and no prohibitions): 「他几乎侧身站着，右肩和右脚在前，后脚跟离地，重心轻轻落在前脚掌上，前手半伸着悬在肩膀高度。进攻者的肩膀刚开始为一记大幅度的右摆拳蓄力——就在这一瞬间，主角的前拳已经打在他的下巴上，从护架上悬着的位置走一条直线，一个短短的滑步把体重送进这一拳。进攻者的头猛地向后一仰，踉跄两步撞上垃圾箱。主角收回到窄窄的侧身站姿，完全静止。」
