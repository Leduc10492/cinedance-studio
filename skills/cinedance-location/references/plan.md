# The place plan for the video skill (`cinedance-scene`)

The video skill reads `place.plan`: a top view in metres drawn from the card. `x` runs to the right of the card's view, `y` away from its camera; facings are clockwise degrees seen from above (`0` along the card's view, `90` to its right, `-90` to its left). Numbers come from the prompt's map, checked on the picture. Example: `plan_example.json`.

## Fields
- `card_cam: [0, 0]`, `card_facing: 0`: the card camera.
- `marks`: each thing as a point `at` (radius `r`), a wall or row `line`, or a table or hut `box`; `exit: true` for a way in or out, `opening: true` for a window or door the frame may look through, `low: true` for a low thing (a table, a bench, a car bonnet).
- `spots`: where people stand or sit, `at` plus the words the prompt prints ("at the red table, on the back-door side").
- `ceiling_m` (interiors): the ceiling height in metres, read from the card (a cottage room about 2.3, a flat about 2.6, a hall 6 or more, a saloon car about 1.2). Give the place `exterior: false` as well; without it the video treats the place as outdoors and ignores the ceiling. From a ceiling of 2.4 m or more the video's high wide set-ups stay 0.3 m under it; a lower room or a car gets its wide from a corner just above head height.
- `setups` (beside the plan, in the place): camera positions named by the place's things; the card's own viewpoint gets `card: true`.

## A passage
A corridor, a keel catwalk or a carriage aisle has one action line, along its length. Set-ups near that line flip the fight line from shot to shot and leave full frames to the high wide only. `card_build.py spec.json --out cards/ --plan` writes `<id>.plan.json` for a passage spec (`view.length_m`, `width_m`, `ceiling_m`, `side_m`):
- `A` the card's own view at the near end; `B` at the far end, looking back down the length; `C` beside the passage level with the spots, looking across it (through a doorway, a bay or from a girder beside a catwalk): its medium and full frames are the fight's profile shots;
- all three stand on the card camera's side of the action line (`action_line`); `line_side: "side_wall"` goes into the video spec's `blocking.line_side`;
- two spots on the line 1.4 m apart (kicking range), the near side with a gap where `C` looks in, a mark `across` for `C` to see.
Move the spots and the set-ups to the story's places on the card; keep every set-up on the one side.

## Spots against the card camera
- Every spot stands at least 1 m from `card_cam`: the card camera stands where nobody in the story stands, and the video spec keeps `card_cam` off every spot. The video has no service opener by default (`cinedance-scene` 2.3.2: the first story shot starts at 0 s). With `opener` on in the video spec, a 1 s wide with everyone at their spots opens the clip from the plan's set-up on the camera side whose view is farthest from the card's (25–100 degrees off it), else from the high wide; the card's own view only when the place has no other set-up.
- People face across or toward the card's view. A person who faces away from it (chairs turned to a view, a bench at a parapet, a seat facing a windscreen seen from behind) shows a face only from in front of them: draw that floor into the card and the plan, 2 m or more clear between them and the thing they face, or seat them across the view.

## A prop drawn on the card
- Name the story prop on the card's map with its count and place ("one blue plastic lunchbox with its lid open on the red table"), so the card shows exactly what the story needs.
- In the video spec, that thing's `sheet` is the card's own tag; the card then carries its design and count:

```json
"things": {"lunchbox": {"name": "the blue plastic lunchbox", "sheet": "@kitchen", "count": 1}}
```

- A prop the hands work with in close shots (a key, a letter, a hand-wrap) gets its own prop sheet as well, made with the [prop design guide](../../cinedance-scene/references/prop-design.md); its `sheet` is then the prop sheet's tag.

## How the video uses the card
- Image reference only, never a first or last frame. Role line: "the space, materials and light of {place}; use only the place". A prop sheet's role line: "use it only for the {thing}'s design and size, and place exactly {N}".
- No shot repeats the card's view: no story wide and no service opener (off by default; with `opener` on, a 1 s wide from another set-up, cut in the edit), unless the place has no other set-up. Story wides come from high set-ups 30–50 degrees off it.
- Every shot's light comes from the card. Another hour or state needs another card, made by edit; never write night over a day card.

## Vehicle interior
- `x` runs across the car (right of the card's view), `y` from the open rear door forward; `exterior: false`, `ceiling_m` about 1.2.
- Every seat is a spot; seated people face forward, so their faces come from set-ups ahead of them: through the windscreen from the bonnet, from the front passenger footwell looking back across, and the rear-view mirror (a set-up with `mirror`) for a driver who looks back without turning.
- The card is parked; rain or traffic belongs to the video's `weather` and sound, outside the windows.
