# Style Prefix

The STYLE PREFIX is the style anchor: the spec's `style_prefix` (one clip), or the bible's `style_prefix` for every part of a film (a bible's older `style` field is read the same way). Since 1.2.0 the scene engine prints it as the prompt's first block, verbatim, adding `风格：` when it does not open on a clause label, and drops its own look sentence from the story paragraph; CHECK CD-STYLE names words that break the rules below. It defines persistent render grammar; it does not describe the current shot plan. It is the only home for style in the prompt. In a prompt written by hand, it goes at the top in the same way.

## Style gate: ask for missing inputs

The prefix needs two inputs from the user:

- **medium:** rendering type and realism (live-action, 2D animation, stylized 3D, and so on)
- **look:** palette, tone, or a style reference

Take each from the highest available source below. When either is not supplied, stop before writing the prompt and ask for exactly the missing item in one short question, offering two or three concrete options drawn from the brief. Do not substitute a neutral default, and do not infer medium or look from genre, location, subject, or mood words alone. Derive the other clauses (lighting philosophy, camera rendering, surface realism, physics, continuity) only from the supplied inputs and the answer. Settle a missing medium before shot design; when only the look is missing, shot design may continue while the question is open. Deliver the generation prompt after the answer. A local edit of an existing prompt does not trigger the gate.

## Source priority

Build the module from the highest available source:

1. User-supplied STYLE PREFIX or explicit style specification
2. User-supplied style image, color card, or visual reference
3. Active project references with a consistent visible look
4. Explicit words about medium or look in the request, script notes, or stated user preferences

Genre, period, location, subject, and mood words are not a source for medium or look; when nothing above supplies them, the gate applies.

Copy an approved or explicitly locked prefix verbatim, including LUT names and supplied control strings. Change only clauses covered by the current request; do not silently clean up or relocate an `Audio` clause in a locked block. When a new instruction conflicts with a locked clause, apply the authorized override or surface the smallest unresolved conflict outside the prompt. From a visual reference, extract only observable palette, contrast, exposure, source and shadow behavior, atmosphere, texture, perspective, composition, material rendering, and motion character. Do not infer camera brands, film stocks, sensors, shutter, frame rate, or resolution from appearance alone.

If a style-reference handle exists, bind its function under `ACTIVE REFERENCES` and also state the extracted visible result in `STYLE PREFIX`. The reference controls look only; it does not silently control identity, blocking, action, or shot design.

## Project lock and scene variation

When a reusable project lock is active, keep only the clauses that materially govern multiple scenes stable. These may include `Style`, `Cinematography`, `Lighting`, `Camera`, `Surface realism`, `Performance`, `Physics`, `Composition`, `Continuity`, and `Technical`.

Vary only clauses the project designates as scene-dependent; `Color` is scene-dependent only when the project file says so. Keep the project's lighting philosophy stable here, but place actual local sources, direction, exposure, shadows, and light changes in the execution block. Create a prefix variant when the user requests or authorizes a different visual regime, such as dream, archive, flashback, or another medium.

Once approved, copy every stable clause verbatim into later prompts. Do not paraphrase the cinematography or tonal core from scene to scene.

When synthesizing a new prefix from one scene, generalize scene evidence into reusable categories: material classes rather than named props, a performance register rather than the current gesture, and a composition grammar rather than the current ending image. Except in a `Color` clause designated scene-dependent, do not name active subjects, handles, props, locations, events, or camera paths.

When the project intentionally mixes fidelity classes, bind stylization by class rather than applying one geometry label globally. Characters and architecture may use moderate low-poly planes while vehicles retain recognizable automotive proportions and continuous body panels, and smoke, fire, water, or lens effects use their own softer volumetric language. A project medium does not automatically impose the same polygon reduction on every object or effect.

## Writing rules

These rules are the authoritative form of every new `STYLE PREFIX`. An approved or locked prefix is copied verbatim even where it differs; surface a conflict outside the prompt instead of fixing it silently.

### Two tests for every sentence

1. **It says how things render, not what is there.** Medium, texture, tone, light behavior, palette, lens character, material response, acting register, weight. Not who or what is in the scene, what they do, where the light comes from in a particular shot, or what condition something is in.
2. **It is true in every shot** of this prompt (in every scene, under a project lock). Read the sentence against each shot; if one shot makes it wrong, it belongs in the shots where it is true.

A sentence that fails either test goes to its own home:

- a prop, subject, or action → the shots
- a specific light source, direction, or light change → the shot it lights
- a changing surface state (wet, dirty, wounded, torn, frosted, damaged) → the shot where it is first visible, restated briefly after a cut while it still matters, and only at a shot size where it can be read
- weather and time of day → the clip's `light` sentence and the shots; their palette stays in `Color`

### Concrete, not adjectival

Every clause states what the viewer would see. A word such as 自然、真实、有质感、电影感、高级、氛围感、克制 says nothing to the model; it may stay only when the visible result follows it, and usually the visible result alone is better. Test each phrase: could two people draw two clearly different frames from it? If yes, it is too vague.

| Vague | Concrete |
|---|---|
| 自然的照片质感 | 锐度适中，暗部有细微噪点，快速移动的东西带自然的运动模糊 |
| 只用画面中真实存在的光源 | 反差中等偏高；曝光以暖光照到的区域为准，亮部柔和滚降，不硬切成白块；没被照到的地方压成深蓝，仍能看清轮廓 |
| 皮肤、毛发和布料的质感真实 | 皮肤能看到毛孔和细小绒毛，侧光下额头鼻尖有一点油光；布料能看出织纹和褶皱走向 |
| 克制、生活化的表演 | 表情幅度小，情绪从动作的快慢和停顿里看出来 |

Where the user gave no texture (film, digital, grain), take the medium's render grammar from `craft/medium-grammar.md` (for live-action: pores and fine hair, highlight roll-off, glow around bright practicals, natural motion blur, focus falloff only where lens and light allow). Do not invent a film stock, a grain level, or a palette.

### Form

- One paragraph, no line breaks, bullets, or sub-headings. In the spec or bible it is the `style_prefix` string; the engine prints it as the first block, as is when it starts with `Style：`, otherwise after `风格：`. The scene's light comes from the location card, in the story paragraph.
- Each clause: English label, full-width colon `：`, Chinese body, ending in `。`. Inside a clause, separate the visible results with `，` or `；`.
- Clauses in this order, each at most once: `Style`, `Cinematography`, `Lighting`, `Color`, `Camera`, `Surface realism`, `Performance`, `Physics`, `Composition`, `Continuity`, `Technical`.
- `Style` is always present and carries the medium. The user's look appears in `Style` (a film look, a texture), in `Color` (a palette), or in both. Every other clause appears only when it has an effect in every shot; never fill a clause for completeness.
- A clause is as long as its visible results need, usually two to four of them. Cut a result that repeats another clause or fails a test, not one that is concrete.
- Supplied names and control strings (a stock, a LUT, an aspect ratio the user asked to have in the prompt) are kept exactly.

### What each clause must state

| Clause | States (as visible results) | Goes elsewhere |
|---|---|---|
| `Style` | medium and realism; texture: sharpness, noise or grain (grain only when the user gave a film look), how fast motion renders; tonal character | subjects, setting |
| `Cinematography` | a cinematographer only when the user named one; otherwise the photographic grammar it implies, as visible results | shot sizes, camera paths |
| `Lighting` | contrast level; exposure priority (which areas are exposed correctly); how highlights behave (roll-off, glow around practicals); how deep shadows go and whether they keep detail; shadow edges hard or soft; how faces take light (one side lit, the other in shadow) | which fixture lights what, directions, light changes → the shot |
| `Color` | real hues with their carriers and hierarchy (60/30/10 optional); overall saturation and where color is strongest; how skin renders under the main light | an accent seen in one shot → that shot |
| `Camera` | perspective and field of view (at most one anchor, from `camera-optics.md`); depth of field and what the out-of-focus background looks like; persistent movement behavior | a specific move or position → the shot |
| `Surface realism` | per material class, the visible detail: skin, hair or fur, fabric, glass, metal, ground | wet, dirty, torn, wounded states → the shot |
| `Performance` | amplitude and where feeling shows (tempo, pauses, hands, eyes) | a character's task or gesture → the character's `want` or the shot's `acting` |
| `Physics` | per class, the visible weight and inertia: liquids, cloth, footsteps, animals | props, specific actions |
| `Composition` | the framing grammar as visible results (对称、大面积留白、主体偏一侧并留出视线空间) | the current ending image |
| `Continuity` | project-wide stability policy | per-cut state |
| `Technical` | only visible behavior the user asked to have in the prompt | invented 8K, frame rate, aspect ratio, model, resolution |

### Never in the prefix

Props, named characters or subjects, actions or events, shot sizes, camera paths, specific light sources or directions, surface states that change, dialogue or sound, quality stacks (masterpiece, 8K), and negative lists. Outside a locked prefix, add a negative such as `不要 3D 渲染感` only for a requested look or a demonstrated failure, and prefer the positive statement of the wanted look.

### Template and example

```text
Style：[medium, realism, texture, tonal character]。Cinematography：[...]。Lighting：[...]。Color：[...]。Camera：[...]。Surface realism：[...]。Performance：[...]。Physics：[...]。Composition：[...]。Continuity：[...]。Technical：[...]。
```

Write only the clauses that pass. A finished example (live-action rainy night at one shop front; the user's look: 冷蓝雨夜配便利店暖白灯光; no texture given, so the render grammar comes from `medium-grammar.md`):

```text
Style：写实真人实拍，像真实摄影机在雨夜现场拍下的素材，锐度适中，暗部有细微噪点，快速移动的东西带自然的运动模糊。Lighting：低调夜景，反差中等偏高；曝光以暖白灯光照到的区域为准，灯具本身轻微泛光，亮部柔和滚降，不硬切成白块；没被照到的地方压成深蓝，仍能看清轮廓，不死黑；人和动物只有朝光的一面亮，另一面落进阴影，阴影边缘柔和。Color：约六成是深蓝偏青的夜色（天空、街道、湿路面和雨幕），三成是暖白偏琥珀的店内灯光及它在玻璃和湿地面上的反光，一成是猫身上的橘色；整体饱和度偏低，只有暖光照到的地方颜色饱满，肤色在暖光下保持自然。Camera：接近人眼的标准视角（约 47° 对角视场），直线不弯；景深中等，主体清楚，背景里的灯虚成柔和的圆形光斑。Surface realism：皮肤能看到毛孔和细小绒毛，侧光下额头鼻尖有一点油光；布料能看出织纹和褶皱走向；动物的毛一簇簇分得开；玻璃和地面的反光随视角变化。Performance：表情幅度小，情绪从动作的快慢和停顿里看出来，手上的事做得认真、不表演给镜头看。Physics：水滴落地有重量，溅开后很快散掉；布料跟着身体动作有短暂的滞后；脚步落地有承重；动物的动作轻，起落带着警觉和弹性。
```

The shop light spilling through the glass, the wet pavement, and a coat soaked by rain are not in it: each is written in the shot where it is seen.

Do not repeat the prefix anywhere else in the spec.

## Color hierarchy

Use a non-numeric palette when sufficient. When a color hierarchy is useful, 60/30/10 is an optional shorthand, not a required formula; preserve authored ratios and colors. For example:

```text
Color：60% [dominant real hue and its large-surface carrier], 30% [secondary real hue and its subject or major-light carrier], 10% [accent real hue and its story-critical carrier]。
```

- **60% dominant:** environment, background, or overall color field.
- **30% secondary:** principal subject, wardrobe, furniture, or major light field.
- **10% accent:** small story-critical prop, mark, costume detail, or contrast cue.

Treat the ratio as visual hierarchy, not pixel measurement. Name real hues and the scene elements carrying them. Derive all colors from the user's instructions or visible references. If neither exists, ask under the style gate. Never overwrite reference colors. Use a concise non-numeric palette instead when the scene is intentionally monochrome, neutral, or multicolored without a clear hierarchy.
