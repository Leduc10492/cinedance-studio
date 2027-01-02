# Style Prefix

A new `style_prefix` defines the tonal and textural continuity of **one scene**. Use one compact opening paragraph. A sequence in that scene may span several clips. Preserve a supplied project lock and any verbatim wording across the clips it covers. The writer prints the prefix first. Read the Writing rules for the division of work.

## Style gate: ask for missing inputs

The prefix needs two inputs from the user:

- **medium:** rendering type and realism (live-action, 2D animation, stylized 3D, and so on)
- **look:** palette, tone, or a style reference

Use the highest available source below. If either choice is open, ask only for the missing choice and offer concrete options. When the user has authorized a trial or an independent draft, choose a provisional direction and flag it outside the prompt. Preserve the existing direction for local edits.

## Source priority

Build the module from the highest available source:

1. User-supplied STYLE PREFIX or explicit style specification
2. User-supplied style image, color card, or visual reference
3. Active project references with a consistent visible look
4. Explicit words about medium or look in the request, script notes, or stated user preferences

Genre, period, location, subject, and mood words are not a source for medium or look; when nothing above supplies them, the gate applies.

Preserve the agreed look and exact technical controls. Copy the entire prefix verbatim only when the user explicitly locks its wording. Change only clauses covered by the current request; do not silently clean up or relocate an `Audio` clause in a locked block. When a new instruction conflicts with a locked clause, apply the authorized override or surface the smallest unresolved conflict outside the prompt. From a visual reference, extract only observable palette, contrast, exposure, source and shadow behavior, atmosphere, texture, perspective, composition, material rendering, and motion character. Do not infer camera brands, film stocks, sensors, shutter, frame rate, or resolution from appearance alone.

Keep the actual style-reference handle and its scope in the references. Extract the visible tone and texture for the prefix. Identity, blocking, actions and shots follow the brief.

## Project lock and scene variation

In native scenes, `delivery.style_source` records provenance. Project inheritance and a request containing an old prefix both default to an editable style. Recast legacy Lighting, Color and Surface realism headings into shared tone, source positions and shot detail. Preserve protected strings in `delivery.keep` and verify their survival. Use the boolean `delivery.style_verbatim: true` only with explicit approval and matching source text. Keep lighting coverage even for locks. See [opening](../../cinedance-direct/references/opening.md).

Use a locked `style_prefix` from the spec or project bible unchanged, including any supplied labels, LUT, technical settings and control strings. Inherit the agreed medium and recurring rendering properties. Let two scenes in the same project differ in tone only within the user’s choices. For a new scene, test the prefix across that scene's camera reversals, shot sizes, and changes of light. A lighting change can shift brightness across the cut while the contrast curve, grain, or brushwork remain recognizable.

## Writing rules

Write one natural Chinese paragraph beginning with `Style：` and ending with `。`. Describe the shared medium, tonal range, palette relationships, highlight and shadow response, and characteristic surface of the image. Pick the properties that distinguish this scene. Use one flowing sentence or a few short ones. No mandatory camera, performance, lighting or technical subheadings. Keep the exact form of a verbatim lock.

### Two tests for every sentence

1. Would it hold in the wide, the reverse angle and the insert, even if the subject moved or a lamp switched off? Keep only shared tone and rendering in the prefix.
2. Can a viewer recognize the result? Replace a label like “电影感” with concrete distinctions such as how bright edges soften, which dark tones separate, or how a drawn edge catches paper grain.

### Where the details go

| Creative decision | Home |
|---|---|
| Medium, visual fidelity, shared color bias and saturation, contrast curve, highlight roll-off, black level, grain or stroke | `style_prefix` |
| Fixed source and its position in the set, original state of a practical, established time and location | `place.light` and the location card. The original card stays authoritative. |
| Scene-specific art direction, visual separation of figures and the set | `treatment.look`. Ground the scene in actual surfaces and color relationships without restating the prefix. |
| Angle, perspective, field of view, scale, framing, focus falloff, movement | The shot’s framing, `force` and Quick `composition`. Preserve actual approved camera constraints. |
| Where light falls, which surface sets exposure, visible catchlights, occlusion, shadow edge and direction, reflected color | The corresponding shot. Quick uses `beats[i].light`. A timed change goes with the action in `do`. Recalculate screen direction from the same world source after a cut. |
| Surface state and optics at this distance, wetness, dust, skin, fibers, specular highlights | Material identity in design or reference. The visible response in this view belongs to the shot. |
| Performance, weight, speed, blocking, sound, technical and continuity constraints | Acting, action, camera, sound and closing fields already provided by the workflow. |

For a return to the same setup, carry forward state and only describe a newly visible consequence. Honor the scope of an edit to an existing prompt. Preserve the approved local lighting and the end state of any change. Keep user-provided control strings intact.

### Form

The first paragraph should be independently reusable for the shots in this scene. For a photographic scene it might read

```text
Style：写实真人实拍，低饱和的青灰中保留轻微暖色。高光收得柔和，暗部有层次，细颗粒均匀，轮廓清楚而不生硬。
```

For a drawn scene it might read

```text
Style：二维水彩，冷灰里透出淡赭，留白清透，暗色叠染仍看得出纸纹，边缘有细小的洇痕。
```

For example, a station canopy has a continuous row of lamps over the platform. Keep their placement in the scene. A wide view might show a pale band on the concrete stopping short of the track. A close view might hold detail on the ticket’s white paper while the brim shadows the eyes. The two shots share the rendering specified above. Derive these choices anew for each scene.

### Medium and material

Consult [medium grammar](craft/medium-grammar.md) as needed. For photographs distinguish the tone curve and grain from the light on a specific face. For hand-drawn work distinguish edge and layering behavior from a particular cast shadow. For CG or mixed media preserve established differences in fidelity and actual material identity. Give the shot only details readable at its distance. Avoid invented film stock, lens models, LUTs or texture names.

## Color hierarchy

Use a simple relationship between real hues, saturation and value. Honor source colors and any supplied ratios. If a 60/30/10 design helps, place the dominant field, secondary area and accent on the actual subjects and surfaces in the scene or shot. Keep the prefix limited to color relationships shared by all angles. Never add an object to satisfy a ratio.
