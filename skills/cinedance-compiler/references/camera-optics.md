# Camera and optics

> 1.2.5. For a prompt the user wrote or designed (`cinedance-compiler` § Faithful path), this module is advice: add a field-of-view block to a shot only when the user asks for lens control or a take came back with the wrong perspective; never one in every shot by default. Tell the user what you would change and let them decide.

Control the visible camera result with the fewest non-redundant instructions. Place shot size, optical result, physical camera placement, movement, focus, and ending composition inside the `SHOT` or `SEGMENT` that uses them. Do not output standalone `CAMERA` or `OPTICS` sections.

## Specify the camera as a physical path

Expand a named movement as:

`method + target + starting position or state + path + destination or ending composition`

Name one primary camera target for each continuous beat. Multiple visible subjects do not imply multiple camera targets.

Distinguish three movement families: translation (dolly, truck, crane, arc, track; produces parallax), rotation (pan, tilt, whip pan; no parallax), and optical change (rack focus, zoom). Do not let one family stand in for another, such as a zoom imitating a dolly when parallax is expected. `craft/lens-and-movement.md` lists motivations for each.

Use one dominant camera behavior per beat. Combine movements only when their physical path is compatible and visually clear, such as a lateral track with a small pan maintaining composition. Reject contradictions such as fixed camera plus orbit, simultaneous push-in and pull-back, or a zoom used to imitate physical camera travel without authorization.

For a continuous take, define the complete path once. Later `SEGMENT` blocks state only the next landing, changed screen arrangement, action beat, focus change, and ending image. Repeat a path property only when it changes or must survive a fragile transition.

## Choose only useful optical outcomes

Select no more than the properties that materially affect the shot:

1. physical observation distance
2. foreground-to-background perspective relationship
3. background compression or environmental visibility
4. focus behavior when story-critical
5. distortion behavior when faces, architecture, or edge geometry require control

Outside a library block, do not stack camera distance, field of view, compression, bokeh, depth of field, distortion, and anti-drift when several phrases describe the same result.

## Match lens character to content

- intimate face with surrounding space important: close wide perspective
- natural documentary action: normal perspective
- medium portrait or gentle isolation: short telephoto perspective
- tight emotion, distant observation, surveillance, or sports: telephoto perspective
- environmental action or strong near/far relationship: wide perspective
- large geography with straight architecture: wide rectilinear perspective
- macro or very small detail: use an insert when shot design or that structural change is authorized; otherwise preserve the authored shot structure

Do not mix incompatible lens characters inside one unbroken optical beat. Framing and lens character are separate: a close-up is not automatically telephoto, and an environmental shot is not automatically wide-angle.

## Field-of-view library

Lens control works through the visible optical result, not camera metadata. Write the field of view in degrees and the result it produces; do not use millimetres, f-stops, ISO, or lens brand names as the primary control (millimetres may stay as internal shorthand). Pick one block per shot by content type, adapt the subject words, and write it in the shot, after the spatial blocking and before the look. A block is the shot's whole lens description: do not add further distance, bokeh, or compression phrases to it.

### Choose by content type

| Content | Block |
|---|---|
| A face close to the lens with the environment still visible | 84° |
| A medium portrait | 29° |
| A tight emotional close-up | 18° |
| Distant, hidden observation | 8° (foreground occlusion required) |
| Natural documentary action, ordinary coverage | 47° |
| Wide environmental action | 84° |
| Large-scale geography | 107° |
| A detail or insert | 29° or 18°, as its own shot |

Do not mix a face portrait, environmental geography, and a macro detail in one lens beat: the lens drifts. Give each its own shot and its own block.

### 47° 标准视角

```text
约 47° 对角视场，标准镜头的视角，机位距主体 3 到 5 米，接近人眼的透视。画面没有明显畸变，脸和身体比例自然，景深适中，背景看得清但不夸张，扎实、经典的电影构图。
```

### 84° 经典广角

```text
约 84° 对角视场，经典广角镜头的视角，机位距主体 1 到 1.5 米，需要时略微仰拍。透视明显但自然地拉开，前景的身体显得更大、更近，环境一直延伸到画面边缘，空间纵深清楚可读，建筑直线保持笔直，画面边缘不弯曲。
```

### 107° 直线超广角

```text
约 107° 对角视场，直线透视的超广角镜头，机位距前景主体 0.5 到 0.8 米。最近的前景显得很大，周围环境向画面四边铺开，前后景都清晰，直线保持笔直，画面边缘有轻微色差，四角亮度均匀，画面不鼓成球面。
```

### 29° 短长焦人像

```text
约 29° 对角视场，短长焦人像镜头的视角，机位距主体 4 到 6 米，近景是靠焦距拉近的，不是机位贴近。主体非常清晰，背景开始向主体身后压缩，脸部比例好看且稳定，背景化成柔滑的虚焦，主体从环境里清楚地跳出来。
```

### 18° 经典长焦

```text
约 18° 对角视场，经典长焦镜头的视角，机位距主体 6 到 8 米。背景被强烈压缩，远处的东西像叠在主体身后很近的地方，极薄的焦平面只让眼睛和关键五官清晰，前景和背景都化成柔和的虚焦，画面像是从远处看过去。
```

### 8° 超长焦观察

```text
约 8° 对角视场，超长焦观察镜头的视角，机位距主体 20 到 25 米。背景被极度压缩成一片柔和的色块，只有主体是清晰的，其余全部化成柔滑的虚焦，画面像远处偷拍、野生动物纪录片或体育转播。前景必须有遮挡：画面下方三到四成被虚化的前景物体占据，成为大块深色的虚焦形状，从远处框住主体。
```

## Focus and multi-shot consistency

Use focus changes only when they reveal, transfer attention, or clarify an authored action. Define one lens character within each continuous shot and change it only at a cut or an explicitly requested zoom.

Across continuity cuts, preserve geography, screen direction, gaze, body orientation, prop state, and light direction. Authored time jumps, montage, and location changes may establish new states. Do not repeat a lens lock at both the beginning and end of every shot. Use one local positive stability sentence only after optical drift occurs; add a local negative only if the same failure persists.

For a lateral move where depth matters, one soft foreground element passing between lens and subject makes parallax readable. Add it only when the location plausibly contains it.

## Handheld behavior

Describe handheld movement as an operator carrying camera mass. Select one or two visible qualities: shoulder-mounted weight, restrained breathing, step response, small settling correction, or imperfect human reframing. Do not stack every handheld quality or automatically add `no gimbal`, `no drone`, `no digital jitter`, and similar exclusions.

## Camera and optics check

- the shot has one clear camera target
- start, path, and destination are physically compatible
- framing, physical distance, lens character, and focus do not contradict one another
- camera terminology does not outweigh the visible scene unless camera choreography is the primary event
- numeric data supports rather than replaces the visible result
- rejected lenses, rigs, angles, and coverage have not leaked into the prompt
- each continuous shot retains one coherent optical behavior
