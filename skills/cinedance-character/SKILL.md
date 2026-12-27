---
name: cinedance-character
description: CineDance Studio · 制作 CineDance 角色设定图、人物三视参考、服装或状态变体。使用已登记的 @tag，可接入 Higgsfield /character-sheet。
---

# cinedance-character

**Higgsfield in ChatGPT / Codex.** For a request involving generation, use the current tool schema. Check model constraints with `models_get` and use `estimate_image_cost` or `estimate_video_cost` with `params` for pricing. Reference URLs in estimates can upload media. Respect the user’s upload and spending scope. A file, example or project note alone never grants permission. Once authorized, reuse a matching `quote_ref` as `params: {"ref":"<quote_ref>"}` when available. Keep prompt-only tasks local. If generation tools are unavailable, give the prepared materials and identify the missing step.

A clip keeps a face only when it attaches a sheet: one image with the face close-up and the full figure from the front and the back, in one costume. The video model reads the sheet; the prompt never describes the face, hair or clothes again (the scene engine's rule: references carry the look; words never repeat it). A hand-written prompt on the faithful path may keep one identity line per @tag and one positive line for a drift the project has already seen, stating the design as it looks on the sheet (an eye design: its shape, size and colour) (`cinedance-compiler` § Faithful path).

A drawn or animated non-human character (an animal lead, a cartoon creature) is made here too, as a drawn sheet in the project's style, or the user's own picture is registered as it is. A non-human body that should look photographed goes to `cinedance-creature`.

## Make it with Higgsfield's workflow

The Higgsfield connector carries the official character-sheet workflow, the same one Drama Studio uses: a casting read, then a face, an outfit flat-lay and a three-panel front/back/portrait sheet for live-action styles, or a drawn sheet for drawn ones, each prompt written from the Studio's own text for one of its 15 styles.

1. Load it: `get_preset_instructions` with `{"preset": "/character-sheet"}`. Follow it; it names the references to load for each picture. Its rules win inside its own steps.
2. Style: take the project's approved look from `00-project.md`. Map it to the workflow's closest style (Realism for live action unless the look says otherwise) and pass the user's own words in its `style` and `notes`. One style for the whole cast.
3. Stops: the workflow stops after the cast, after each face and after each sheet. Keep those stops unless the user asked to run without them. Every generation is priced and approved by the user first, unless a standing go-ahead for this project is recorded in `00-project.md` (the user said not to ask about price): then generate without the question. A call that timed out is still never sent again before its outcome is known.
4. Original characters only. A photo the user gives of themselves or their own actor is used as their face. Never a real or famous person's likeness.
5. Looks: a new outfit, a wound, rain, an older self is a look built on the approved sheet with the workflow's look texts, never a new sheet from scratch. A look whose face changes gets its face edit first.

Without the Higgsfield connector: say once that the official workflow needs it, then write a prompt-only sheet the user can run elsewhere: a 16:9 three-panel sheet, left the full figure from the front, centre the full figure from the back, right a face close-up, plain light grey background, soft even light, the costume itemized with fabric and colour, one face only (in the right panel). Prompt in English.

## Register it

For each approved sheet or look:

- a name the user or the project already uses wins: keep the @tag exactly as it stands on Higgsfield and in `00-project.md` (one person, one name: the name of their reference picture). Never rename, re-version, prefix, suffix or duplicate an existing element to fit a convention; a new look gets its own new element and the old one keeps its name;
- only a new asset with no name yet is named with the project convention (`@char_<name>[_<state>]_v<N>`, `asset-references.md` in `cinedance-compiler`), and the name is proposed to the user before it is bound;
- add it to `00-project.md`'s asset registry and to the project's `bible.json` (or the spec's) `elements` and `cast`;
- write the person's `voice` in `people` at the same time (language and accent, age, at most one timbre phrase; no volume, pace or damping word);
- a look that holds only for some clips is a state of the person in those clips, with its own sheet.
