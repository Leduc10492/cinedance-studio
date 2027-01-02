---
name: cinedance-creature
description: CineDance Studio · 设计摄影质感的原创非人类生物，从灰模、面部和材质到定稿。手绘或动画角色由 cinedance-character 处理。
metadata:
  version: '3.0'
---

# cinedance-creature v3.0 — photographed creatures: sculpt, face, swatches, final

**Higgsfield in ChatGPT / Codex.** For a request involving generation, use the current tool schema. Check model constraints with `models_get` and use `estimate_image_cost` or `estimate_video_cost` with `params` for pricing. Reference URLs in estimates can upload media. Respect the user’s upload and spending scope. A file, example or project note alone never grants permission. Once authorized, reuse a matching `quote_ref` as `params: {"ref":"<quote_ref>"}` when available. Keep prompt-only tasks local. If generation tools are unavailable, give the prepared materials and identify the missing step.

> Adapted from Higgsfield Talents Hub, cinedance-creature 3.0. Prompts stay in English: these are still-image prompts for Seedream and Soul, tested in English; the Chinese-body rule of CineDance applies to video prompts.

One original character per image, made to look like a real photograph of a real costume or creature: a hard phone flash on a dark wall, or a staged screen test. The look comes from a fixed four-step recipe, not from adjectives.

## Inside CineDance

- This skill makes photographs only (the builder's text is photoreal whatever the card says). A drawn, painted or animated creature or animal does not come here: its sheet is a drawn sheet through `cinedance-character`, or the user's own picture kept as it is.
- For a standalone request, keep the card, prompts and checked pictures together. A human in a costume goes to `cinedance-character`.
- 项目内先查 [项目资产](../cinedance-scene/references/project-assets.md#继续项目)。沿用角色键 `people.@id`、现有 `sheet` 和 `character` 类别。生物卡保留创作细节，项目只登记对应关系。无需建立新的资产类别或手改 `00-project.md`。
- 需要选片时按[候选与选定](../cinedance-scene/references/project-assets.md#候选与选定)保留各阶段图片。灰模用 `sculpt`，人面用 `face`，每份材质用 `material` 与独立 `slot`（如 `swatch_1`）。逐步验图选中，按构建器 `*_refs.txt` 顺序将对应候选编号记入正式候选的 `inputs`。实际生成引用按工具要求传原始来源，候选编号不能充当任务 ID。
- 只有获准的 `final` 才用 `select … --approve` 关联角色。已有正式照片可直接登记。Quick 与完整模式的 `cast` 用原角色键，只附正式图。改选同一形态的修订稿沿用标签并升版本，另一形态走已有角色状态。
- Give it a `voice` in `people` if it speaks, and a want and a task like any person (`cinedance-acting`).
- The clip never redescribes its body: count-critical parts (limbs, horns, tails) are settled on the clay sculpt and carried by the picture. Use the role in `cast` like any other person. In an unmanaged scene list its photo in `elements`.

## What it does and does not do

Does:
- designs one original character: any mix of human, animal, insect, object or material, in any world, scale or mood, with or without a role, a prop and a backstory;
- writes the design as one JSON card;
- runs `scripts/creature_build.py`, which writes every prompt word for word and checks it;
- lists the generation requests and their credits, and runs them only after the user says yes;
- checks every image by eye against the card and fixes the right step.

Does not:
- a human with a human body and head, in any costume (a fantasy one too): that is `cinedance-character`;
- multi-view sheets, turnarounds, close-up sets: this skill makes one photo. `cinedance-character`'s photographed sheet is built for people (one adult with a real human face); a drawn or animated creature gets its drawn sheet there;
- video or motion prompts: the finished photo is the creature's sheet, and the clip is written by `cinedance-direct` or `cinedance-compiler`;
- scenes with several characters, crowds, landscapes;
- real people: faces are synthetic, never matched to or named after anyone;
- known characters, mascots or a living artist's style: design an original instead;
- text, logos or captions in the image.

## The recipe

| Step | What it fixes | Model | Input | Takes |
|---|---|---|---|---|
| 1 sculpt | silhouette, pose, proportions, costume, props, framing, before any colour | Seedream 5.5, Recraft 4.1 or Soul 2.0 | prompt | 2 per model |
| 2 face | everything human: pores, lines, eyes, age | Soul 2.0 | prompt | 2 |
| 3 swatches | real materials and colour, one per material | Soul 2.0, 1:1 | prompt | 1 each |
| 4 final | one photo of the sculpt with the face and the materials | Seedream 5.5 | prompt + sculpt + face + swatches | iphone 3, screen test 2 |

Step 2 runs only when the character has a human face. Each step is checked by eye before the next one starts.

## Generations cost credits

- The skill writes prompts and a request list first. It spends nothing on its own.
- Before a run, and before every retake: check the current cost of each request with `estimate_image_cost`, show the plan with takes and credits, and wait for the user's clear yes. No generation before it. Inside a CineDance project with a standing go-ahead recorded in `00-project.md` (the user said not to ask about price), skip the price check and the wait; the rule about a timed-out call still holds.
- The builder's requests set `use_unlim: false`: credits pay, not an unlimited allowance (`references/models.md`).
- After a timeout the outcome is unknown: do not send the call again until you know whether the job exists (a returned job id, the generation history, or ask the user); it may already exist and be paid for. A resend needs a new yes.
- Run the steps in order. The final needs the chosen sculpt, face and swatches as job ids.

## The card

The agent fills one JSON object in English; the builder turns it into every prompt. Prompts stay in English; answer the user in their language. Edit the card, never the built prompt. Full schema with allowed values: `references/card.md`. Three complete examples: `examples/cards/`.

| Group | Fields |
|---|---|
| who | `id`, `world`, `concept` |
| frame | `framing` (chest-up, waist-up, full-length), `angle`, `aspect` |
| anatomy | `body`, `head`, `appendages` (count, name, root, joint, end), `hands`, `feet`, `forms`, `pose`, `expression` |
| costume | `costume` (up to 4 pieces), `prop` |
| face | `human_face`, `face` (who, skin, hair, eyes, shirt) |
| materials | `materials` (1 to 4: name, swatch, colour, where, optional ref), `finish` |
| final | `counts`, `wear` (2 to 3 marks), `giant`, `scale_note`, `mode` |
| requests | `sculpt_models`, `sculpt_takes` |

Design rules (details in `references/anatomy.md`, `garments.md`, `materials.md`):
- Count every part. Every appendage gets its count, root, joint and end in one sentence.
- Say what carries the weight: how many support limbs, which foot type, the centre of mass over the feet.
- Keep the silhouette readable: limbs a little away from the torso, appendages apart, nothing across the face or over a root.
- At most two silhouette novelties. Pick the simplest body plan that carries the idea.
- Describe only what is inside the frame. A waist-up card has no feet.
- Build garments around the anatomy: openings, slits, gussets, collars below crests, straps around shells, footwear shaped to the foot or bare feet.
- The sculpt is grey: no colour words in anatomy, costume or prop. Colour goes to the swatches and `finish`.
- Materials are zones with borders: every `where` line says where the material ends. A human face belongs to the face reference.
- Role, profession, prop and backstory are welcome when they show: through costume and prop, not through prose.
- Write what is there, not lists of what is not. (The builder's fixed sentences below keep their own wording.)
- Never use glossy words: cinematic, realistic, photorealistic, highly detailed, masterpiece, epic, stunning, beautiful, 8k and the like; no camera brands or lens numbers. The builder stops on them.
- Every design is original.

## Step 1: grey clay sculpt

Choose the model by the character, and alternate models in one batch so the forms get different handwriting:

| Model | Use for |
|---|---|
| Seedream 5.5 | the most exact anatomy and costume; complex creatures; giants |
| Recraft 4.1 | clean readable forms, a strong silhouette, a bit more playful |
| Soul 2.0 | the best human faces and poses |

By default the builder lists all three models with 2 takes each. Narrow it with `sculpt_models` when the choice is clear (a giant with many parts: Seedream 5.5; a mostly human character: Soul 2.0 and Seedream 5.5).

What the builder writes (`{field}` comes from the card):

```text
A grey clay sculpt of {concept}, made like a ZBrush digital sculpt: one uniform matte grey clay over the whole figure, costume and props, with no colour and no paint.
{framing phrase}, {angle}, in a {aspect} frame, the figure centred.
Body: {body}. Head: {head}. {one sentence per appendage}. Hands: {hands}. Feet: {feet, if set}.
Sculpted surface forms: {forms, joined with "; "}.
Costume and props: {costume pieces; prop}.
Pose: {pose}; {expression}. Plain black background, soft studio light from above and one side, the whole silhouette readable.
```

The appendage sentence: `{count} {name} emerge from {root}, connect through {joint}, and end {end}.` ("emerges / connects / ends" for one).

Check by eye (full list in `references/checks.md`): grey clay only, black background, framing as in the card, every count right, every root attached, a readable silhouette, the costume and prop present.

Defects: colour or paint, an extra or missing part, an appendage without a root or fused to the body, merged limbs, a missing costume piece, a second figure, a pedestal or several views, a different crop. A defective sculpt is never sent to the final: fix the card and redo it. The final copies the sculpt's pose and framing exactly, so choose the sculpt for counts and silhouette first.

## Step 2: face donor

Only when `human_face` is true: the character has a human face, even partly. Skip it for animal heads, insects, aliens and any non-human face; the final then has no face reference.

What the builder writes:

```text
An ordinary {face.who}, {face.skin}, {face.hair}, {face.eyes}, a calm neutral expression, looking straight into the lens. Chest-up, front view, a plain {face.shirt, default "dark grey t-shirt"}. One direct flash from the camera, a plain dark wall close behind, a sharp shadow on the wall beside the head. No makeup and no retouching: every pore, line and stray hair stays visible.
```

Takes: 2 (Soul 2.0, 3:4). Check: pores, lines and stray hair visible; age, skin, hair and eyes as in the card; flash and dark wall; no makeup, no costume, no creature feature.

Faces are synthetic. Describe a person nobody knows: age, origin, skin, hair, eyes. Never name, describe or match a real or famous person, never identify a face, never compare a face with real people. The builder stops on "looks like", "resembles", "famous" and similar words. If a take strikes you as resembling someone known, drop it and make another without naming anyone.

## Step 3: material swatches

- One swatch per material, one to four per character, the dominant body surface first. At least one swatch goes into every final.
- Large or identity-carrying surfaces get a swatch. Small parts (a brass seal, a chain, horn colour) get a `finish` line instead.
- A world shares its swatches: keep the same `name`, `swatch` and `colour` letter for letter in every card of that world, generate the swatch once, and give its job id as `ref`. Only `where` changes per character.

What the builder writes:

```text
Macro photograph of {name}, the material filling the whole square frame edge to edge, seen straight on. {swatch}. {colour}. Direct flash from the camera, sharp across the whole frame, natural colour. Only the material, with no animal, no object outline, no background and no text.
```

Takes: 1 each (Soul 2.0, 1:1); a second only if the first fails. Check: the material fills the frame, its structure and colour match the card, it is sharp, there is no animal, object, background or text.

## Step 4: the final photo

References go to Seedream 5.5 in this order: Image 1 the chosen sculpt, Image 2 the face (only with a human face), then the swatches in card order. The prompt names each image by number.

What the builder writes:

```text
Image 1 is the grey clay sculpt: keep its silhouette, pose, proportions, costume, props and framing exactly. Image 2 is the face: use its skin, eyes, brows and age for the human face only, with the expression of the sculpt. Image 3 is {material 1 name}: copy this material onto {material 1 where}. Image 4 is ...
The character is {concept}. {finish sentences} {counts}. Wear: {wear, joined with "; "}.
{chair line, giants only}
{photo block}
```

Without a human face the Image 2 line is left out and the swatches start at Image 2.

Chair line, for `giant: true` (with `scale_note` joined after a comma):

```text
An ordinary white plastic chair stands beside the character for scale.
```

The photo block is the last paragraph and the only part that changes between modes. The prompt never names a phone brand; the mode is just called `iphone`.

`iphone` (default): for the most real look and a feed hook.

```text
A casual phone snapshot taken with the built-in flash: one hard light straight from the camera, a plain dark grey wall close behind with a sharp shadow of the character on it, a stained concrete floor where the floor is in frame, slight noise and muted colour, dirt and wear left as they are. An ordinary, unstaged photo.
```

`screen_test`: a staged test in a dark room, for casting sheets, pitches and key images.

```text
A staged screen-test photo in a plain dark room: one shaped key light from high on one side, a clean frame, the character posing for the camera, a sharp shadow falling across the dark grey wall, the corners of the frame falling into darkness.
```

`screen_test_light`: an option, the same test on a light grey studio backdrop.

```text
A staged screen-test photo on a light grey seamless studio backdrop: one soft key light from the side, a soft shadow on the backdrop and the floor, a clean frame, the character posing for the camera.
```

Takes: iphone 3, screen test 2. The builder writes all three finals; `--requests` lists iphone and screen_test, and screen_test_light is added by hand when the user wants it.

Check by eye, side by side with the sculpt: the same silhouette, pose and framing; counts as in `counts`; the face from the donor; each material copied from its swatch and sitting on its zone; the `finish` colours; the wear marks; the photo look of the mode (iphone: hard flash, sharp shadow on the dark wall, concrete floor, noise); the chair for a giant only; one character, no text.

Defects: pose or framing drift, a changed count, an invented material or one on the wrong zone, a material across its border (hide over the human face), a donor face pasted on a non-human head, the glossy render look, soft even light in iphone mode, a chair on a non-giant or none on a giant, text or a second character.

## Fixing

| What is wrong | What to change |
|---|---|
| anatomy, counts, pose, framing, costume shape | the card, then redo the sculpt and the final. Never patch the final |
| the face | the `face` fields or another donor take; keep the sculpt |
| a material looks wrong or invented | the swatch: a sharper `swatch` sentence or another take |
| a material on the wrong zone | its `where` line, with the border named |
| the photo look | only the mode (the photo block) |
| too clean or glossy | sharper `wear` marks; iphone mode |
| the giant does not read as big | `giant: true` and a `scale_note` |
| the final drifts from a good sculpt | another final take; if it persists, simplify the character |

After any change, rebuild with the script and use the new prompts.

## Generations and credits per character

The draws and credits each step takes are in `references/notes.md`: open it when you quote the price (§ Generations cost credits).

## The script

Run from the skill folder (Python 3.9+, standard library only):

```text
python3 scripts/creature_build.py card.json                # every prompt, the reference order, then the check
python3 scripts/creature_build.py card.json --out DIR      # also writes DIR/{id}_{step}.txt and DIR/{id}_refs.txt
python3 scripts/creature_build.py card.json --requests     # the request list as JSON; nothing is sent
python3 scripts/creature_build.py card.json --check-only   # only the check
python3 scripts/creature_build.py --self-test              # rebuilds examples/cards and compares with examples/prompts
```

- `OK` or `ERRORS`: errors mean the prompts are not used. Typical errors: a missing field, a banned word, an appendage `end` without a preposition, a count that is not a number, 0 or 5 materials, wrong wear count, an aspect a model does not offer, a real-person word in the face.
- `ADVICE` (`rewrite: "advise"`, the plugin's default; the card's own `rewrite` field or `SCENE_REWRITE` sets it): a rule of taste the card leaves aside, with the prompts built as the card says: the number of materials (over four), wear marks (one, or over three), costume pieces (over four), a full-length frame without `feet`, a count written without a number word, a banned word, a focal length, an appendage `end` without its preposition. Use them when the user asked for that design; otherwise fix the card. Under `rewrite: "fix"` each of them is an error as shipped. A missing field, a wrong type, an aspect or a model that does not exist and a real-person word in the face are errors in both.
- `WARNINGS`: read and decide. Examples: a colour word in the sculpt, a long prompt, feet set on a waist-up frame, an appendage missing from `counts`, an unknown key.
- Exit codes: 0 OK, 1 errors, 2 usage.
- Run `--self-test` after any change to the script; it must print `SELF-TEST OK`.

## What the answer looks like

Before generating:
1. Two or three lines: who the character is, framing and aspect, human face yes or no, giant yes or no, the materials.
2. The card (JSON).
3. The builder's result: the step prompts, the reference order, `OK`.
4. The request plan: steps, models, takes, credits, then the question to run it.

After each step: the images with their names, what matches the card and what does not, as facts; then the next step or the fix.

When the user asks only for prompts, give the card and the built prompts, and nothing about running.

## Files (each opened on its condition, never all at once)

- `scripts/creature_build.py`: the builder and checker.
- `references/card.md`: every card field. Open it when a field's allowed values are unclear.
- `references/anatomy.md`: counts, roots, support, silhouette. Open it for a body with extra or unusual parts.
- `references/garments.md`: costume, openings for anatomy, props. Open it when the creature wears or carries something.
- `references/materials.md`: swatches, zones, borders, world library, wear. Open it at step 3.
- `references/checks.md`: what to look at in every image, defects, fixes. Open it when an image comes back.
- `references/models.md`: model facts, requests, credits. Open it before the first request of a session.
- `references/notes.md`: draws and credits per character, pilot notes. Open it when quoting a price or when a step keeps failing.
- `examples/cards/`, `examples/prompts/`: three cards of one world and their built prompts (the self-test). Open one card when writing a first card.
