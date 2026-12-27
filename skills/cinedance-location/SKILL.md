---
name: cinedance-location
description: CineDance Studio · 为 CineDance 制作场景图卡、同地点不同状态的参考图说明和场景平面图，核对机位、空间和主光。
metadata:
  version: 1.3.1
---

# cinedance-location

**Higgsfield in ChatGPT / Codex.** For a request involving generation, use the current tool schema. Check model constraints with `models_get` and use `estimate_image_cost` or `estimate_video_cost` with `params` for pricing. Reference URLs in estimates can upload media. Respect the user’s upload and spending scope. A file, example or project note alone never grants permission. Once authorized, reuse a matching `quote_ref` as `params: {"ref":"<quote_ref>"}` when available. Keep prompt-only tasks local. If generation tools are unavailable, give the prepared materials and identify the missing step.

> Adapted from Higgsfield Talents Hub, cinedance-location 1.3.1. Prompts stay in English: these are still-image prompts for Seedream and Soul, tested in English; the Chinese-body rule of CineDance applies to video prompts.

A card carries one place's geography (ways in and out, landmarks, where people stand), context and light, which the video copies into every shot. Use the user's cards first; write one only for a place, hour or state with none.

## Inside CineDance

- A card is made per place, hour and state before any clip of that place (`cinedance-direct` asks for it in D1; `cinedance-scene` lists it as an `ASSET:`). Use the project's approved look: a stylised project takes its `style` here (neon noir, pastel, sci-fi, mythic); a natural one stays `natural`.
- The card owns the light: the scene engine never rewrites it. Another hour or weather is another card made by edit.
- Write the place's plan (`references/plan.md`) when the card is approved: `cinedance-scene` reads `place.plan` to compute set-ups, sides and whose face each shot sees.
- Register the approved card as `@loc_<place>[_<state>]_v<N>` in `00-project.md` and use that tag as the scene spec's `place.card`.
- A drawn, painted or animated project: this script's fixed sentences are photographic (a still photograph on 35mm film), so its card is written by hand in the project's style anchor with the same content (the view form for the kind of place, every way in and out, the landmarks, one visible source of light, the place empty), or the user's own picture is registered as the card. The plan (`references/plan.md`) is written here either way.
- An anamorphic look on a card is `cinedance-lens` (Anamorphic Lab on the finished card); this script's cards name no lens.

## Workflow: spec, script, lint, Seedream
1. Fill a spec (JSON, one card or a list), every slot in English (the lint fails Cyrillic; answer the user in their language): `references/spec.md` lists the fields; `references/specs.json` holds one built example per kind. An edit spec (`base`, `change`, `what`) builds a second state.
2. `python3 scripts/card_build.py spec.json --out cards/` writes `cards/<id>.txt` and lints it. Every card prints OK before it is sent. `SPEC` names a missing or wrong field; `FAIL` quotes the lint (a person, negative, camera or lens, lettering or production word in a slot, too few sizes in metres, no way in or out); `advice` is a rule of taste the spec leaves aside, with the card built as the spec says (`rewrite: "advise"`, the plugin's default: an animal or a person the user wants on the card, a frontal or overhead view, a palette of two colours, two light sources, a place without sizes in metres, a negative or a camera word in a slot); pass each one on, or, for a wording line, rewrite the slot as what is seen. Under `rewrite: "fix"` (the spec's field or `SCENE_REWRITE=fix`) each of them is a `SPEC` or `FAIL` as shipped. A missing field, the card's fixed structure, a brand or a name, Cyrillic and an under-age word stop in both. `medium` other than photographic is a `SPEC` that names the hand route above. `warn` is advice.
3. Send the text as it is to Seedream 5.0 Pro, 2k, 16:9, then check the picture. Change the spec, never the built text.

The script writes word for word every sentence that sets the look: where the view stands and how wide it is ("The view stands ...", "The frame takes in a wide view ...") and the soft near edge, "one source lights the place" clipping to pure white, the falloff and local colour, "the shadows stay deep", the tonal key (low-key; by day the soft low-contrast day sentence), the matte texture sentences, the palette line, the 35mm colour negative film sentence, the register and the closing paragraph in positive words: the place "stands empty and still, waiting for its people", every surface "plain, unmarked", the view "three-quarter and asymmetrical", "One light source, {source}, lights the whole place". Slots carry only film and stills-photography words. A card names no camera, lens, lens value or negation (the lint fails them); "the camera" or "the lens" in a slot is written "the viewpoint".

No brands and no names in any slot: "a chain coffee shop", "a 1970s Soviet saloon car", never the make, the chain or a person (the lint fails a brand, a job like "bartender", an animal, Cyrillic and glossy words like "polished").

```
{"id": "...", "kind": "room|hall|passage|street|exterior|nature|other_world|vehicle", "place": "...", "region": "...",
 "era": "...", "hour": "...", "weather": "...", "left": "...", "centre": "...", "right": "...",
 "landmarks": ["a way in or out", "..."], "light": {"name": "...", "colour": "...", "from": "...", "covers": "...",
 "dark": "..."}, "air": "...", "palette": ["four colours"], "mood": "three words", "style": "natural"}
```

## View forms (the script picks them from the kind)
- **room**: the corner form. "taken from one corner of the room diagonally across into the opposite corner"; the far corner on the left third; `left` = the short wall's one or two plain things; `centre` = the long wall's things from the corner ("a table by the corner, then the sink"); `right` = the largest thing at the right edge. Walls are named by what they hold (`short_wall`, `long_wall`); "back wall" draws a wall facing the camera. "Both walls run away from the corner at an angle" closes it. Ask for 4 draws; keep a three-quarter one.
- **hall**: the same corner form, looking diagonally across the hall into its far corner. `view.long_side: "left"` mirrors a room or hall: the far corner on the right third, the long wall on the left (`left` = its largest thing at the left edge, `right` = the short wall's things).
- **passage** (corridor, keel catwalk, carriage aisle, ship passage): one-point down its length, the viewpoint close to one side; the far end small on the left third (`view.third`), `side` the near side running out past the right edge, `other` the side running away steeply; no off-axis angle. Inside a hull, ship, aircraft or train the card closes it all round (`closed`: the openings, or `false`).
- **exterior**: a building's near corner on the right third; its front runs away left, foreshortened.
- **street**: the far end on the left third; the near row (`side`) runs toward the viewpoint and out past the right edge, growing larger as it comes nearer. Only a street, or an exterior that names a shop, gets the shopfront and street-name sentences.
- **nature**: the line (shore, path, river) enters at a bottom corner and runs to the far third; the near ground blurs.
- **vehicle**: from outside through its wide-open door, diagonally across the cabin; "every seat is empty, the driver's seat included". A long cabin (bus, tram, carriage, van) still comes back down the aisle in about half the draws: 4 draws, keep a three-quarter one.
- **other_world**: Another world only: "a real, untouched {place} on another planet, photographed on location for a feature film" plus the location-photograph sentence; `built: true` drops "untouched". An invented earthly place (a fantasy village) is a real place of its region and era.

## Style
`style` natural takes "The palette is muted". A stylised place (neon noir, retro-futurist, pastel, sci-fi, mythic) takes the bold designed palette and its register; softness, matte surfaces and the one motivated light stay the same.

## Composition
- The card camera stands where nobody in the story stands or sits: the video spec keeps `card_cam` off every spot (`references/plan.md`).
- Name every door, route and landmark the scenes use, the clear floor (`clear`, `clear_m`), and familiar-size things for scale (a 2-metre door). Draw exactly the props and counts the story needs.

## Light
- One motivated, visible source (lamp, sun, window, glow): its colour, direction (`from`), what it covers, what stays dark. A second source only if the scene has one, weaker and local. Bounce (`bounce`), reflections and falloff stay.
- Sun from the side or against the camera, never behind it (the script refuses "behind the camera"). Beams need air. Weather, fog and one hard source make the strongest cards. A white place by day (snow, whitewash, salt, clouds) comes back high-key: give it dusk, night or a low sun against the camera. A moving light freezes; the video prompt writes its cycle.

## Models
- **Credits.** Every draw and edit spends the user's Higgsfield credits (3–4 draws a card, 4 for a room or a long cabin): before any generation, rerolls and edits included, name the draws, check the price with `estimate_image_cost` and wait for a clear yes (inside a CineDance project with a standing go-ahead recorded in `00-project.md`, where the user said not to ask about price, name the draws and generate without the question); after a timeout the outcome is unknown: do not send the call again until you know whether the job exists (a returned job id, the generation history, or ask the user); a resend needs a new yes.
- **Seedream 5.0 Pro** (`seedream_v5_pro`, 2k) for every card: rooms, vehicles, streets, nature, other worlds, and every edit.
- **Soul Cinema 1.5** (2k, enhance_prompt false) only when the user asks for its look; `card_lint.py --model soul` warns. It centres a stream or a road, draws shop lettering, bends a room's lines and lifts its light, seats a car's camera, paints other-world rock and cannot edit.

## Check every card
1. `card_build.py` prints OK (it runs `scripts/card_lint.py`; a hand-written card: `python3 scripts/card_lint.py [--model seedream|soul] card.txt`). Examples that pass the lint: `references/example_*.txt`.
2. Full size: three-quarter, not one-point; one source, deep shadows, no stray lamp; soft, matte; no person or reflection; no letters; no black letterbox bars (about 1 draw in 140); straight verticals; geography, scale, hour, props and counts match the story; photographic, never painted.
3. One reroll with a corrected spec, then fix by edit or remake.

## Second state by edit
Attach the base card as image reference on Seedream; send only the built edit (`card_build.py` on an edit spec):
`Keep everything exactly: the geometry, the viewpoint, the width of the view, the light, the materials and every thing in its place. Change only {one thing}: {what changes}.`
- One change per edit (the hour and the weather are two edits, the second on the first one's card); `card_lint.py --edit` OK (warns past 120 words); no new source (a lamp, lightning, daylight) unless `new_light: true`; "Change only the hour" keeps "the direction of the light" and may bring the new hour's source. `references/state_edits.txt`.
- A crowd version is the only card with people: adults at their own business (`crowd: true`), none near the viewpoint, none looking toward it.
- A new base card or look comes from text only; an attached card gets copied.

## The video plan
For `cinedance-scene`: `place.plan` is a top view in metres read from the card (`x` to the right of its view, `y` away from its camera); fields, `ceiling_m`, props on the card and the card's video use (image reference only, never a frame): `references/plan.md`, `references/plan_example.json`. A passage: `card_build.py spec.json --out cards/ --plan` writes `<id>.plan.json` with set-ups from both ends and a side, all on one side of the action line (`blocking.line_side`).
- Every spot stands at least 1 m from the card camera.
- People face across or toward the card's view; one facing away shows a face only from in front: draw 2 m or more of clear floor there, or seat them across the view.
