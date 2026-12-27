---
name: cinedance-lens
description: CineDance Studio · 用户指定 anamorphic、变形宽银幕、椭圆焦外或横向眩光时，撰写适用的场景图或视频镜头描述。
---

# Anamorphic Look

How to make a generator actually produce an anamorphic image instead of a generic photo with the word "anamorphic" in it. The model does not obey the lens name; it obeys the *visual evidence* of the lens. Every block below writes that evidence in.

**Output language:** talk to the user in their language; everything that goes into the prompt is Simplified Chinese. The blocks below are already Chinese; adapt the bracketed parts and never paste or write an English sentence into the prompt.

**Names:** do not add a camera, lens, or film manufacturer on your own; describe the look. A name the user supplied (a stock number, a LUT, an approved STYLE PREFIX) is kept exactly as given, as `cinedance-compiler` requires.

## Inside a CineDance prompt

Use this skill only when the user asks for an anamorphic look. There are two routes, and they combine:

**Route A, on the reference (Higgsfield's Anamorphic Lab).** Put the lens on the location card itself, then make every shot from that card. Anamorphic Lab is a free local Mac app (not a skill) with six lens models built from real designs: depth-based focus falloff, tall oval bokeh, curved edges, dark corners, grain. The prompt then only asks to keep the reference's photographic look. In Higgsfield's harbor test the images and the clip from the lens card came out with a paler sky and a softer background; dark corners showed in the clip only, and the lens crops the edges (check that doors and paths the scenes need are still in frame). Use it when the whole place should carry one lens. The user runs the app; this skill writes nothing for it.

**Route B, in the spec.** The scene engine writes the lens itself: set `place.glass: "anamorphic"` (the engine's `glass` values: `spherical`, `anamorphic`, `vintage`), and per beat, where a close lens matters, `force.view` from the engine's list of views (`ana40`: sharp on the eyes, the lights behind melt into tall upright ovals; search `cinedance-scene/references/vocab.md` for `ana40`; do not read that file through). Film-stock words (section 4) go into `treatment.look`. Never write lens words into `do` or the acting fields: the engine rewrites or flags them.

**Route C, in the words of a hand-written prompt.** For a prompt written outside the engine, write the visible evidence: the persistent lens character in the look line, and in each shot that shows it the named focus point, what dissolves, and the object the ovals and the flare sit on (sections 2 and 3). One lens anchor per shot. The closing technical line in section 5 is for still location plates only.

Medium and look still come from the user under the style gate; this skill does not choose a palette or an aspect ratio for them.

## 1. Pick the focal length from the job

| Job | Focal | Diagonal FOV | Why |
|---|---|---|---|
| Location / establishing / geography | 24 mm | ~84° | default for locations; room reads, depth stacks |
| Location with a hero object or depth layers | 35 mm | ~63° | keeps blur usable, less edge stretch |
| Tight interior, narrow street, vehicle | 40 mm | ~57° | when 24 mm would hit the walls |
| Medium shots / performance | 50 mm | ~47° | faces still readable |
| Portrait / inserts | 85 mm | ~29° | flattering proportions |

A close face on 24 mm stretches. For character plates use 85 mm (portrait), 50 mm (full body), 35 mm (groups); put a face close to a wide lens only when that invasive, distorted closeness is the effect the shot wants.

For video generators write the field of view in degrees, not millimetres: `约 84° 对角视场，变形宽银幕镜头的直线透视，整个镜头用同一支镜头。`

## 2. Anchor "strong blur" in physics

"Strong blur" alone does nothing on a wide lens. Blur on 24/35 mm only exists when the camera is **close** to a foreground subject and the aperture is **wide open**. Always write:

1. **Focus point**, one named object: `焦点锁在最近的那条白线上 / 那把椅子上 / 第一根柱子的边缘`
2. **Distance and height**: `机位距焦点 1–3 米`, lens at knee / waist / chest height
3. **Aperture**: `光圈全开`
4. **What dissolves**, naming the layers: `前景的 X 化成一片柔滑的虚焦，远处的 Y 融进柔和的模糊里`

Without a named focus point the model keeps everything sharp.

## 3. Describe the bokeh and flare as objects

The anamorphic signature, written as objects, never as a bare adjective:

```
[湿地面 / 水洼 / 灯泡 / 窗口的亮光] 上的高光虚化成竖向拉长的椭圆光斑，[画面里最亮的那个光源] 拉出一道长长的蓝色横向眩光
```

- Ovals are **vertical** (stretched up and down), not round.
- Streak flares are **horizontal**, usually blue; name the source they come off. If the only source is warm (tungsten, fire), write `暖橙色横向眩光`: a blue streak off a tungsten lamp reads fake.
- No bright source in frame means no streak. Give the frame one highlight (a lamp, a horizon band, a wet reflection) so the flare has a reason to exist.

## 4. Pair the film stock with the light

Describe the stock by its balance and speed (unless the user named one):

| Scene | Stock wording |
|---|---|
| Night, interiors, dusk, tungsten | `灯光型 500 度彩色负片颗粒` |
| Daylight, overcast, sun, pastel | `日光型 250 度彩色负片，颗粒细腻` |

## 5. The closing technical line (still location plates only)

A location plate is normally `cinedance-location`'s card, whose script names no lens. This line is for a plate the user asks to have written by hand with the anamorphic look. Append it to that prompt, adapting the bracketed parts:

```
35mm 胶片拍摄，[灯光型 500 度 / 日光型 250 度] 彩色负片颗粒；变形宽银幕 [24/35/40]mm 镜头，带轻微的横向眩光和柔和的高光晕染；色彩自然、贴近真实；环境里有真实的物理细节——[浮尘 / 薄雾 / 雨丝 / 飘动的烟 / 水洼涟漪]；粗粝的纪实胶片质感，一张实拍的胶片照片。空无一人的场景，所有表面素净。
```

State the wanted look positively; do not stack quality words or name the look to avoid. Rain reads only when it is **backlit** by a lamp or neon and falls in visible streaks: `雨被路灯从背后照亮，落成一道道看得见的雨丝`.

## 6. Camera anchor and angle

Anamorphic wides fall apart without a hard physical camera position. For a location plate:

```
四分之三侧角度，机位偏在空间一侧，斜着朝 [房间另一头 / 纵深方向] 拍，镜头在 [膝盖 / 腰 / 胸口] 高度[，略微上仰]。
```

One camera, one side of the space, one height. The three-quarter diagonal is what makes the anamorphic depth stack read. In a designed scene the camera position comes from the shot plan; add only the height and the diagonal where the plan leaves them open.

## 7. Aspect ratio

Write the ratio the user gave, in words at the end (`画幅 2.39:1。`), and remind them to set it in the UI as well. When none is given, do not invent one in the prompt: suggest 2.39:1 (the usual anamorphic ratio, 21:9 on flag-based generators) outside the prompt.

## 8. Assembly order (location plate)

1. `电影剧照。` + location in one line + mood
2. Camera anchor (angle, side, height)
3. What is in frame, foreground → background
4. Palette, from the user's look; the 60/30/10 hierarchy is optional shorthand
5. Lighting (source, colour temperature, direction, contrast)
6. Focus point + aperture + what dissolves + bokeh/flare objects
7. Closing technical line

## 9. Failure fixes

| Symptom | Fix |
|---|---|
| Everything sharp | name the focus point, put the camera 1–3 m from it, write `光圈全开` |
| Round bokeh | write `竖向拉长的椭圆光斑` and name what they sit on |
| No flare | add one bright source in frame and name the streak coming off it |
| Fisheye / barrel distortion | add `直线透视`, drop to 35 mm |
| Stretched face | a wide lens close to a person: switch to 85/50 |
| Looks like 3D render | keep the closing line intact: `35mm 胶片拍摄`, the grain, and the physics clause |
| Blue flare on a warm lamp | change the streak to `暖橙色` to match the source |
| A logo or brand appears | a product name is somewhere in the prompt: replace it with a description of the look |

## 10. Negatives

Write removals positively (`色调从边到边均匀一致` instead of naming the gradient to remove). The closing line follows the same rule (`空无一人的场景，所有表面素净`). Flag-based generators: a negative flag with 3–5 single words at most.
