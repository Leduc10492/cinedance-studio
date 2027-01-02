# Lighting and exposure

> An edit of a finished prompt keeps its lighting except where the user requests a change or an observed problem needs a fix. For a new prompt from a script or simple shot list, design each view with the same established sources. Preserve the selected angles, actions and timing.

Preserve the light established by the user's instructions and active references. Do not invent a key, fill, rim, color effect, practical, or exposure treatment merely to complete a lighting description.

The scene prefix carries shared tone and texture. Keep source position in the scene or approved location card. Put concrete lighting, exposure, shadow geometry and changes in the relevant shot. Quick renders `beats[i].light` as ordinary prose immediately after framing. Keep a timed change with the action that causes it. Omit redundant descriptions when a setup repeats.

## Lighting is a priority lock, not decoration

For each setup consider the points below. Write the visible results that matter for this framing. Retain the source through cuts even when it is offscreen.

1. the visible or implied source
2. its direction
3. the camera's side relative to the light
4. which side of the subject is lit and which falls into shadow or rim
5. how bright the background is
6. exposure priority: what is exposed correctly
7. which highlights are allowed

Add the likely lighting failure as one local guard when it is likely (flat front light, a grey night). A continuity cut in the same light states only what changes.

Example:

```text
晨光从她身后、画面右侧照进来。机位留在她的背光一侧；一道窄窄的轮廓光勾出肩线，背对镜头的一面保持暗。曝光以她身后明亮的街道为准。正面不补光。
```

Name the surface or atmosphere carrying the light. Prefer `傍晚的阳光照亮水泥地上方的浮尘` to abstract prestige phrases.

## Backlight, silhouette, and practicals

For contre-jour, use this lock in the shot:

```text
主体始终在镜头和更亮的背景之间，机位留在主体的背光一侧。脸保持在深阴影里，除非特意照亮；只靠轮廓光、边缘光、湿面高光、眼神光和环境反光勾出细节。正面不打主光，曝光不拉平，不加美颜补光。
```

If earlier generations came out flat, strengthen it: 「整个镜头按背光曝光，不按脸曝光。脸可以压进阴影里，轮廓和剪影撑起画面。」

For a practical light, identify the fixture or visible source, the area it reaches, falloff, and the relevant exposure relationship. Do not let an unexplained off-camera light override an established practical setup.

## Changing or intermittent light

Avoid a light change the story does not need: once the light changes, every later shot that shows it must state the new state, and the `STYLE PREFIX` may describe only light that holds in every shot. When a change stays, tie it to its source or event: a door opening, lamp switching off, passing vehicle, muzzle flash, flickering sign, fire, or moving shadow. Describe what surface changes and what state remains afterward.

In a flicker or strobe scene, keep subject and camera motion continuous while only illumination changes intermittently. Use this control only when flicker is authored or a demonstrated failure requires clarification.

## Atmosphere and materials

Describe light through smoke, dust, haze, rain, glass, wet pavement, skin, fabric, metal, or other material only when that interaction is visible and relevant. Coordinate the atmosphere source and motion with `action-physics.md`; do not use lighting language to invent new weather or particles.

## Night scenes

When a night scene risks rendering as low-contrast grey and the location has the sources, separate a cool ambient base from one warmer local source and name a surface that catches highlights. Do not invent a source; if only one source exists, let the rest fall dark. `craft/light-and-color.md` offers setups by feeling when light is unspecified.

## Local failure controls

State positive geometry first. Add at most one local boundary such as `正面不补光` only when a known or strongly likely failure would destroy the intended lighting relationship. Do not append a generic lighting-negative list.

## Lighting check

- the light source or direction is supported by the request or reference
- camera, subject, and source geometry agree
- bright and dark planes are readable
- exposure priority is stated only when needed
- local light does not duplicate the project-wide STYLE PREFIX
- changing light has a cause and ending state
- no invented fill, rim, practical, particle, or color effect has entered the shot
