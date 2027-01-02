# Scenecraft v2 · 构图和场景质感

[Joey · All My Claude Skills for Better Prompting](https://higgsfield.ai/@joeysnoisygroup/blogs/all-my-claude-skills-for-better-prompting)。用于构图、可见细节、布景和多视角。CineDance 标准场景卡采用原生七段构建，按入口将这些观察写进规格。下方五段结构用于独立摄影参考图。人物版不替换空场景底图。

## 适用边界

以下摄影段落用于独立摄影稿。主体的造型、用户明确要求的天气、色彩、光源和画风优先。五段或六段中的第二段只排除叠加界面，不消除用户明确要求的实景文字。主卡的组织形式和校验遵循 [实景美术](art-direction.md)，不把独立摄影稿的固定句拼在主卡后面。

## THE PLATE MENU

| Plate | What it is | When |
|---|---|---|
| **A — Environment plate** (the house special) | A location with nobody in it. Light, air, surfaces, set dressing. | Default. Anything that says place, location, world, set, background, establishing. |
| **B — People-in-scene plate** | One or more people placed into a realized environment. | The user wants a person in the frame. |
| **C — Coverage set** | Several plates of the same location from different vantages that must agree on geometry and light. | Reverse angles, a wide plus a medium, a location that will be cut between. |
| **D — Plate edit** | A change to a plate that already exists, with everything else protected. | Swap an element, clear people out, change time of day, add set dressing. |

Photoreal is the default for every plate. A stylized or animated plate only happens when the user asks for it by name, and then the render language changes but the composition method below does not.

## COMPOSITION — THE SILENT PLANNING PASS

None of this appears in the prompt as labels, numbers, or coordinates. It is how the frame gets planned before a word is written.

### The six buckets

1. **Shot DNA** — camera position, height, what it looks at, framing register, the one-line intent of the frame.
2. **Subject and placement** — the focal subject (a person, a doorway, a car, a skyline), where it sits in frame, direction of gaze or motion.
3. **Visible detail** — only what this camera can resolve (see the filter below).
4. **World** — the location as ambience and material, not an inventory of architecture.
5. **Light and air** — direction, quality, temperature, where shadows fall, how the air separates the planes.
6. **Capture and finish** — lens character, grain, grade, the realism close.

### The frame grid

Plan on a 0–100% grid for X (left to right) and Y (top to bottom), then translate to positional prose.

| Plan | Write |
|---|---|
| subject in the left third, X 28–38% | "anchored on the left third" |
| subject in the right third, X 62–72% | "weighted to the right third of frame" |
| horizon at Y 33% | "the horizon sitting on the upper third" |
| horizon at Y 67% | "the horizon low on the lower third, sky filling most of the frame" |
| second subject X 60–85%, deep | "in the deeper background camera-right" |
| symmetrical centered corridor | "dead-centered, the corridor's symmetry holding to the vanishing point" |

Rules that hold: dead-center only when symmetry motivates it. Anything moving gets lead room ahead of it, never trail room. Place multiple figures at different depths rather than in a row. Lead with the foreground mass when there is one, then the subject, then the deep background.

### The resolution filter

Describe what the camera can physically see, not what is true about the subject. For every detail, ask:

1. At this distance and lens, would a real lens resolve it?
2. At this motion, would it survive motion blur?
3. At this light level, would it be visible at all?

If any answer is no, cut it. A car at 60 metres at speed is silhouette, color blocks, and headlight bloom, not badge lettering. A person at 50 metres is silhouette, hair color, wardrobe color, and posture, not jewelry. A face lit by one small source at night is face shape, eye glints, and the wardrobe edges catching light, not pores. Detail is earned by proximity, stillness, and light.

---

## THE FIVE-PARAGRAPH PROSE STRUCTURE

Each independent photographic prompt uses five unlabeled paragraphs (six with people) in this order, written in the voice of a cinematographer describing a real frame: confident, declarative, observational. No headers, no coordinates, no CRITICAL blocks, no rule lists inside the prompt.

**Paragraph 1 — The opening shot.** One long sentence carrying the medium, the framing register, the location and time, the camera position and height, and what the frame is holding. Everything else hangs off this.

**Paragraph 2 — The overlay line.** Keep the image free of decorative text, subtitles, interface elements, borders and labels. Preserve required marks and deliberate text on physical objects.

**Paragraph 3 — The world.** The location as material and ambience, anchored to any attached location reference ("the location carrying from the attached environment reference"). Surfaces, wear, weather on materials, set dressing that earns its place. Background elements get positional language. **Write the place as if it were rented to film:** wear where hands and feet really go, clutter that belongs to whoever uses it, small things slightly out of line. Match the wear to the place, so a cared-for home gets soft wear, not decay. Clean, even, perfectly symmetrical rooms read as 3D renders.
*For Plate B, this paragraph is preceded by a people paragraph (see Plate B).*

**Paragraph 4 — The focal anchor and light.** Whatever the eye lands on — the lit doorway, the car, the skyline, the figure — plus how light arrives: direction, quality, temperature, what it catches, where it falls away, how the planes separate in the air. If the frame has no separate anchor, fold the anchor into the world paragraph and let this paragraph be the light.

**Paragraph 5 — Capture and finish.** The lens character, the grade, the grain, and the realism close, in plain look terms.

### Writing rules inside the prose

- **Write what is there, not what isn't.** "The sleeves end cleanly at the shoulder seam with raw armholes," not an instruction list of negations. Negations live inline in the closing realism sentence, where they act as a quality filter. Never a separate negative prompt block, for any model.
- **References do the geometry and identity work.** When a location or character reference is attached, say it carries identically from the attached reference and spend the words on the moment: what the camera, light, and people are doing right now.
- **No aspect ratios anywhere in the prompt.** Framing is described in words; the ratio is set in the tool.
- **No names.** People are visual handles only: hair color and style, wardrobe, identity markers. Never a character name, anywhere, including placement lines.
- **Standalone.** No references to other scenes, earlier plates, projects, or worlds. Every prompt stands on its own.
- **Age-blind.** Describe people by build, role, hair, and wardrobe, never by an age word.
- **No teeth-showing smiles** unless asked. Default expressions are neutral, held, or a closed-lip smirk at most.
- **In-world text is a physical object.** Signage, printed labels, a painted wall mark: describe shape, material, color, placement, and legibility in the world paragraph, with the exact words in quotes when they should read. Never write it as an exception inside the overlay line.
- **No meta.** No "this image shows," no emotional intent explained. Mood is delivered by what the light and air physically do.

## LIGHT

**Light is direction, quality, and temperature. Never a fixture.** No studio or cinema equipment names of any kind. Objects that belong in the world and happen to glow — a window, a phone screen, a car's headlights, a lit sign, a candle — are set dressing and can be named as objects, but what their light does is still written as direction, quality, and temperature ("a low warm source from the lit doorway camera-left, raking hard across the wet pavement and falling off within a few metres").

Every plate states:
- **Where the dominant light comes from** relative to camera and subject
- **Its quality** — hard and raking, soft and wrapping, broad and even, small and pointed
- **Its temperature** — warm, neutral, cool, and how two temperatures meet if they do
- **What it catches and where it stops** — the edge it rims, the surface it rakes, the zone that falls into shadow

**Color carries a source.** A color with nothing in frame producing it will not render convincingly. Tie every accent to a surface or a light-emitting object.

---

## ATMOSPHERE AND VISIBLE DEPTH

Air is always present and it fills the entire frame, including the foreground. Only add fog, steam or smoke if requested or physically present in this location. Keep clear air distinct from visible weather. Atmosphere is not a visible shape moving through the frame; it is density.

Write it as a continuous scattering gradient from the lens to the horizon: the nearest plane already carrying a whisper of air, every step deeper slightly softer, lower in contrast and closer to the ambient color, blacks lifted at every depth. Name the actual planes of the shot, nearest to furthest.

**The contrast doctrine.** Macro contrast stays low and blacks stay lifted at every depth. Film reads over digital through micro contrast: razor texture in skin, fabric, stone, and metal, heavy grain living in the lifted shadows, and a natural bloom around point light sources. Low macro, high micro.

Scale density to the scene: thin in a clean interior, moderate for most exteriors, heavier for night, weather, or ruin — but always as density and softening with distance, never as shapes.

## Independent photographic finish

For paragraph two use “Keep the frame free of captions, subtitles, labels, timestamps, borders, watermarks and interface overlays.” Treat approved in-world lettering as part of a material surface. For the finish match the approved optics, restrained overall contrast, a gradual highlight shoulder, legible dark tones and locally sharp material response. If occupied, describe skin and hair only where the scale resolves them. For an empty plate omit human details. Match grain and edge falloff to the project. Night sources illuminate only their actual reach. Never add an extra lens look when the master already carries it.

## PLATE B — PEOPLE IN SCENE

The environment still leads. People are placed into it, not the other way around.

**Structure change:** insert a **people paragraph** between the overlay line and the world paragraph. Six paragraphs total.

**The people paragraph:**
- Identify each person by a short visual handle and say their identity carries identically from the attached character reference. Don't re-describe a face the reference shows.
- Wardrobe from the attached wardrobe reference, or written head to toe if there is none.
- When two or more references are attached, state what each one governs.
- Pose, weight, hands, gaze direction, expression, in observable terms ("weight settled on the back foot, right hand loose at her side, gaze fixed across the room screen-right").
- Every person in frame gets something to do, even if it is only breathing and listening.
- Detail passes the resolution filter. A person small in a wide plate is posture and color, not makeup.

**Light on people:** say which side the dominant source lands on, how it falls across the face, where the rim comes from. Skin renders true to its natural tone and never cool-shifts in the grade.

**Scale and contact:** people stand on the ground, with contact where feet meet floor, weight in the posture, and height relative to the world stated when it matters ("the doorframe clearing her head by a hand's width").

## PLATE C — COVERAGE SET

Multiple plates of one location that have to cut together.

1. **Build the master first.** The widest plate establishes geometry, light direction, and palette. Get it approved.
2. **Every coverage plate attaches the approved master** as the location reference and says so in the world paragraph.
3. **State the vantage relative to the master in plain words** — "the reverse angle, looking back from the far end of the row toward where the master was shot," "a tighter medium from the same side, closer to the ramp."
4. **Hold the light physically.** The sun or source that was camera-right in the master is camera-left on the reverse. Rewrite the light paragraph for the new vantage instead of copying it.
5. **Hold time of day, weather, surfaces, and set dressing** identically.
6. Deliver each plate in its own labeled code block, in shooting order, with one pre-prompt check for the whole set.

---

## PLATE D — PLATE EDIT

For changes to an existing image. This is not a regeneration prompt, and writing it like one is what makes an edit drift the whole frame.

Three parts, plain sentences:

```
[Target]: exactly what in the image is changing, located by position and description.
[Change]: what it becomes, with material, color, and light behavior matching the scene.
[Protected]: everything that must stay exactly as it is — composition, camera position, lens, lighting direction and temperature, every other surface and object, and any people with their pose and identity. The change matches the existing grain, contrast, and color rendition of the image.
```

Common edits: clear people out of a plate (target the people, change to the empty environment continuing behind them, protect everything else); day to night (target the light and sky only, change the sources and ambient, protect geometry and surfaces); add or remove set dressing; swap a surface material.

On Seedream 5.0 Pro, this is the native editing pattern. On Nano Banana Pro, attach the plate as the reference and use the same three-part structure.

## REPAIR PASS

| Symptom | Fix |
|---|---|
| Plate reads flat, like a backdrop | The depth gradient is missing named planes, or the foreground carries no air — name the nearest plane and state its softening |
| Plate looks like a 3D render | Too clean and even — add wear, clutter and small misalignments that fit the place, and move the camera off center |
| Plate reads digital and crunchy | Macro contrast language crept up; restate lifted blacks and move the sharpness into micro texture and grain |
| Visible fog or light rays appeared | A mood word implied vapor; rewrite atmosphere purely as density and softening with distance |
| Background too busy or cluttered with detail | Resolution filter skipped — cut every detail the lens couldn't resolve at that distance |
| Subject dead center and static | Re-place on a third and give the frame a foreground mass |
| People look pasted in | Contact, scale, and light-side on the person are missing — add all three |
| Coverage plates don't match | The master wasn't attached, or the light paragraph was copied instead of rewritten for the new vantage |
| Edit changed the whole image | Rewrite as target, change, protected — never a full scene description |
| Captions or labels appeared | Overlay line missing or moved lower; restore it to paragraph 2 |
| Garbled signage | Put the exact words in quotes with material, color, and placement; on Seedream, name the language |
| Colors drifting off a key surface | On Seedream, add a HEX value to that surface |
