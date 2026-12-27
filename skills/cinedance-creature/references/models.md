# Models and credits

Read this when you choose a sculpt model, build the request list or count credits. "Checked 21.11" means the fact was read from the Higgsfield model catalogue or the cost tool on 21 November. Catalogues and prices change: before any paid run, check the cost again and ask the user.

## Which model does which step

| Step | Model | Id | Why |
|---|---|---|---|
| 1 sculpt | Seedream 5.5 | `seedream_5_5` | the most exact anatomy and costume; complex creatures and giants |
| 1 sculpt | Recraft 4.1 | `recraft_v4_1` | clean readable forms, a strong silhouette, a bit more playful |
| 1 sculpt | Soul 2.0 | `soul_2` | the best human faces and poses |
| 2 face | Soul 2.0 | `soul_2` | face donor portrait |
| 3 swatch | Soul 2.0 | `soul_2` | macro material swatch, 1:1 |
| 4 final | Seedream 5.5 | `seedream_5_5` | takes the sculpt, the face and the swatches as image references |

The recipe names "Soul" for faces without a version, and "Soul 2" for swatches. The builder uses Soul 2.0 for both. Soul Cinema 1.5 was tried as an alternative face model on 21.11 (see below).

## Model facts

### Seedream 5.5 (`seedream_5_5`), checked 21.11

- Resolution: `1k`, `1.5k`, `2k` (default `2k`). The builder asks for `2k`.
- Aspect ratios: `auto`, `1:1`, `4:3`, `3:4`, `16:9`, `9:16`, `3:2`, `2:3`, `21:9`.
- Image references: `medias` with role `image_references`, at most 10 images.
- Background option: `auto`, `transparent`, `opaque`. The builder leaves it unset.
- Cost: 3.5 credits per image at 2k.
- A 2k 16:9 render is 2720×1536 and a 2k 3:4 render 1760×2352 (checked 21.11).
- Used for: the sculpt, the plain one-prompt comparison image, and the final.

### Recraft 4.1 (`recraft_v4_1`), checked 21.11

- Resolution: `1k`, `2k`. The builder asks for `2k`.
- `model_type`: use `standard` (the builder sets it).
- Aspect ratios: `1:1`, `3:4`, `4:3`, `4:5`, `5:4`, `3:2`, `2:3`, `16:9`, `9:16`.
- No image references.
- Cost: 8 credits per image at 2k.
- Used for: the sculpt only.

### Soul 2.0 (`soul_2`), checked 21.11

- Quality: `1.5k`, `2k`. The builder asks for `2k` (parameter `quality`, not `resolution`).
- Aspect ratios: `1:1`, `16:9`, `9:16`, `4:3`, `3:4`, `3:2`, `2:3`.
- One optional image reference (role `image`). The builder does not use it.
- Cost: 0.12 credits per image at 2k.
- Used for: the sculpt, the face donor (3:4) and the swatches (1:1).

### Soul Cinema 1.5 (`soul_cinema_1_5`), checked 21.11

- Resolution: `2k`, `4k`. One image reference. `enhance_prompt`: false.
- Cost: 0.12 credits at 2k.
- Tried 21.11 with the same face prompt, 2 takes: for "a woman in her seventies" both takes read as a man. Not in the builder's requests; Soul 2.0 stays the face model.

## What the builder's requests contain

`python3 scripts/creature_build.py card.json --requests` prints one entry per step with `step`, `takes` and `params`. Nothing is sent.

- `1_sculpt`: one entry per model in `sculpt_models` (default all three), `sculpt_takes` takes each (default 2), the card's aspect.
- `2_face`: Soul 2.0, 3:4, 2 takes. Only with `human_face`.
- `3_swatch_N`: Soul 2.0, 1:1, 1 take each. A material with `ref` is skipped.
- `4_final_iphone`: Seedream 5.5, 3 takes. `4_final_screen_test`: Seedream 5.5, 2 takes. Both carry `medias` in reference order: sculpt, face (if any), swatches. The values read `<job id: sculpt>` and so on until you put in the chosen job ids; a material's `ref` is filled in already.
- `screen_test_light` is written as a prompt but is not in the requests. Add it by hand when the user wants the light studio.
- Every request sets `use_unlim: false`.

## Credits per character

Prices checked 21.11: Seedream 5.5 3.5, Recraft 4.1 8, Soul 2.0 0.12 (per image, 2k).

| Step | Default plan | Credits | Lean plan | Credits |
|---|---|---|---|---|
| 1 sculpt | 3 models × 2 takes | 2 × 3.5 + 2 × 8 + 2 × 0.12 = 23.24 | Seedream 5.5 × 2 | 7.00 |
| 2 face | Soul 2.0 × 2 | 0.24 | Soul 2.0 × 2 | 0.24 |
| 3 swatches | 3 × Soul 2.0 | 0.36 | 2 × Soul 2.0 | 0.24 |
| 4 final | iphone × 3 + screen test × 2 | 5 × 3.5 = 17.50 | iphone × 3 | 10.50 |
| Total | | 41.34 | | 17.98 |

- No human face: subtract 0.24.
- A swatch reused from the world library costs nothing.
- Every extra Seedream final costs 3.5, every extra Recraft sculpt 8.
- Retakes come on top. A sculpt redo also means new finals.
