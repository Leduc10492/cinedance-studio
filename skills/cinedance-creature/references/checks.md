# Checks

Read this when images come back. Look at every image at full size, with your own eyes, before you pass it to the next step. Report what you see as facts, with the image name: "sculpt 2: three fingers on the left hand, the card says four". The user decides what to keep.

Run the text check first: `python3 scripts/creature_build.py card.json --check-only` must print `OK` before anything is generated.

## Step 1: sculpt

Pass it on only when all of these hold.

- [ ] One uniform matte grey clay over the body, costume and props. No colour, no paint, no real fur or fabric.
- [ ] Plain black background, soft light from above and one side.
- [ ] Framing, angle and aspect as in the card. Nothing important cut by the frame edge.
- [ ] Every count matches the card: arms, hands, digits, legs, feet, eyes, mouth, horns, wings, tails.
- [ ] Every appendage meets the body at its root and ends where the card says.
- [ ] The silhouette reads: limbs apart from the torso, appendages apart from each other, nothing across the face.
- [ ] Support and weight: the feet sit under the centre of mass, nothing floats.
- [ ] Every costume piece and the prop are there, layered as in the card, with openings where anatomy crosses them.
- [ ] The prop is in the hand the card names.
- [ ] One figure. No base, plinth, turntable, label, text or watermark.

Defects:

- colour or a painted look on the clay;
- an extra or a missing limb, digit, eye or horn;
- an appendage fused into the body, or with no visible root;
- limbs merged with the torso so the silhouette cannot be read;
- a costume piece missing, or melted into the body;
- a second figure, a pedestal, a turnaround, several views;
- a crop that differs from the card's framing.

Choosing between sculpts: the final copies the sculpt's pose and framing exactly. Pick the take with the right counts and the cleanest silhouette first, the best detail second. Sculpts from different models differ in handwriting; that is expected.

## Step 2: face donor

Only when `human_face` is true.

- [ ] One ordinary person, chest-up, front view, looking into the lens, calm neutral expression.
- [ ] Age, skin, hair and eyes as in the card.
- [ ] Pores, lines and stray hairs visible. No makeup, no smooth retouched skin.
- [ ] Direct flash from the camera, a plain dark wall close behind, a sharp shadow beside the head.
- [ ] A plain t-shirt, no logo, no text.

Defects: plastic or airbrushed skin, a beauty-portrait look, a wrong age, a costume, jewellery or a creature feature on the donor, a smile or a pose.

Faces are synthetic. Never identify a face, never compare it with a real person, never search for it. If a donor face strikes you as looking like someone known, do not name anyone: drop that take, make another, and tell the user only that a take was dropped for resemblance.

## Step 3: swatches

- [ ] The material fills the square edge to edge, seen straight on.
- [ ] The structure from the card's `swatch` sentence is readable: units, arrangement, fine grain.
- [ ] The colour matches the card's `colour` sentence.
- [ ] Sharp across the frame, flash light, natural colour.
- [ ] No animal, no object outline, no hand, no background, no text.

Defects: a whole animal or object instead of the material, a blurred or tilted surface, a pattern that looks drawn or tiled, the wrong colour, a second material in the same frame.

## Step 4: final

Compare the final with the sculpt side by side.

- [ ] Same silhouette, pose, proportions, framing and costume as the sculpt.
- [ ] Every count matches the card's `counts` sentence.
- [ ] A human face takes its skin, eyes, brows and age from the donor and its expression from the sculpt. The face of a finished character often reads closer to the donor than to the clay face; that is intended.
- [ ] A character without a human face has no human features.
- [ ] Each material is copied from its swatch, not invented, and sits on its zone from the `where` line. It stops at the named border.
- [ ] The `finish` parts have the colours the card gives.
- [ ] The `wear` marks are there, where the card puts them. Surfaces are not perfect.
- [ ] One character. No text, logos or watermarks.
- [ ] Giant: the white plastic chair stands beside the character and shows the scale from `scale_note`. Not a giant: no chair.

iphone mode:

- [ ] Hard flash from the camera: the centre lit, the edges falling off.
- [ ] A plain dark grey wall close behind with a sharp shadow of the character on it.
- [ ] A stained concrete floor when the floor is in frame.
- [ ] Slight noise, muted colour, dirt and wear left in.
- [ ] It reads as an ordinary unstaged phone photo, not as a render.

screen_test mode (dark room):

- [ ] One shaped key light from high on one side; the shadow falls to the other side.
- [ ] A clean frame, the character posing, the corners falling into darkness.

screen_test_light mode:

- [ ] A light grey seamless backdrop, one soft key light from the side, soft shadows on backdrop and floor.

Defects:

- pose, framing or proportions drift away from the sculpt;
- a count changes: an extra finger, a lost horn, a third eye;
- a material appears that has no swatch, or a swatch lands on the wrong zone;
- a material crosses its border, such as hide spreading over the human face;
- the donor face pasted onto a non-human head, or a clay-grey face left over;
- the glossy render look: smooth plastic surfaces, a glow, a shallow-focus blur;
- the wrong photo: soft even light in iphone mode, no shadow on the wall;
- a chair on a non-giant, or no chair on a giant;
- text, a logo, a watermark, a second character.

## What to fix where

| What is wrong | Fix |
|---|---|
| anatomy, counts, pose, framing, costume shape | fix the card, rebuild, redo the sculpt, then the final. Never patch anatomy in the final |
| the human face | change the `face` fields or make another donor; keep the sculpt |
| a material looks invented or wrong | make a new swatch from a sharper `swatch` sentence, or choose a better swatch take |
| a material on the wrong zone or across a border | rewrite its `where` line with the border named |
| the photo look | change only the mode; the photo block is the only part that differs |
| too clean or too glossy | add or sharpen `wear` marks; use iphone mode |
| giant scale unclear | set `giant` and write a `scale_note` |
| the final drifts from a good sculpt | take another final; if it keeps drifting, simplify the character (fewer appendage groups, fewer materials) |

After any card change, run the builder again and use the new prompts. Never hand-edit a built prompt.
