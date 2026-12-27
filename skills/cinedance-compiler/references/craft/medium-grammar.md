# Medium grammar

Each medium has its own visual rules for surface, light, motion, camera, and effects. Use the medium the user supplied (ask under the style gate when it is missing) and write its grammar once, in the `STYLE PREFIX`. Mixing grammars without intent is a common cause of a "generic AI" look.

Describe visible results. Name a studio, director, artist, film stock, or camera brand only when the user supplies it, as `style-prefix.md` requires.

## Photographic live-action

- **Surface:** real skin with pores and fine hair visible in edge light, slight shine on forehead and nose, fabric weave and wrinkles, materials with wear.
- **Light response:** highlights roll off smoothly instead of clipping hard; light glows softly around bright practicals; backlight shows warm translucency through ears and fingers.
- **Motion:** natural motion blur on fast movement; weight and imperfection in human movement.
- **Camera:** real camera mass: dolly, crane, handheld, or locked-off behaviors; focus falloff and shallow depth only where the lens and light would allow it.
- **Effects:** practical-looking: real dust, sparks, splashes, smoke with weight; avoid glowing magic effects unless the story is fantasy.
- **Failure to avoid:** plastic skin, waxy faces, everything in perfect focus, weightless motion.

## 2D hand-drawn animation

- **Surface:** clean line art; flat base colors with hard-edged shadow shapes (one main shadow tone, a deeper tone only in creases); crisp highlight lines on hair and edges facing the light; painted backgrounds with visible brush or paper texture.
- **Light:** shadows designed as shapes, not gradients; soft glow and light bloom added in compositing; colored rim light defining silhouettes.
- **Motion:** animated in steps, with the drawing held for two or three frames, so motion has rhythm instead of smooth interpolation; strong key poses held long enough to read; fast actions use smear or stretched drawings; an impact can flash for a moment in high-contrast graphic frames.
- **Camera:** layered backgrounds that move at different speeds during pans; simulated depth of field with blurred foreground layers; dramatic perspective in action with near objects drawn much larger.
- **Effects:** hand-drawn effects with shaped, cel-shaded smoke, stylized sparks, graphic water and fire forms, geometric debris.
- **Failure to avoid:** soft 3D shading on 2D characters, overly smooth floaty motion, photographic backgrounds behind drawn characters.

## Stylized 3D animation

- **Surface:** simplified, appealing shapes; soft subsurface glow on skin; materials readable but not hyper-real.
- **Light:** soft, colorful, shaped by large sources; strong rim light for silhouette clarity.
- **Motion:** clear poses with anticipation and follow-through; exaggeration proportional to the style; secondary motion on hair and cloth.
- **Camera:** smooth virtual moves but with believable weight; avoid impossible jitter-free swoops unless stylistically chosen.
- **Failure to avoid:** uncanny realistic faces on stylized bodies, constant motion with no holds.

## Real-time game-engine CG

- **Surface:** physically based materials: metals reflect, rough surfaces scatter, worn edges, micro scratches, layered decals of dirt and damage.
- **Light:** dynamic bounce light where a colored source tints nearby surfaces; reflections in glossy and wet surfaces; emissive materials that light their surroundings.
- **Motion:** motion-capture fluidity for bodies; combat can pause for an instant at impact before the target reacts, for weight.
- **Camera:** virtual camera freedom: moves through gaps and over terrain; clean, precise focus pulls.
- **Effects:** particle sparks that bounce on surfaces, smoke parted by moving objects, rigid objects breaking into simulated pieces.
- **Failure to avoid:** everything glossy, over-sharpened, and saturated; clean surfaces with no use.

## Stop-motion and miniature

- **Surface:** handmade textures, fingerprints in clay, felt and fabric fibers, slightly imperfect materials.
- **Light:** small practical lights at miniature scale; very shallow depth of field that reveals the small size.
- **Motion:** stepped movement with tiny irregularities between frames.

## Recognizing a supplied medium

The medium is never chosen for the user. These words in the request count as the user supplying it:

- Words like live-action, 实拍, 真人, photographic, documentary footage: photographic live-action.
- Words like anime, cartoon, illustrated, hand-drawn, cel: 2D animation.
- Words like Pixar-like, cute 3D, toy, character animation: stylized 3D (write the visible traits, not the studio name).
- Words like game-engine look, 游戏 CG, real-time CG, in-engine cinematic: real-time CG.
- Words like claymation, miniature, handmade: stop-motion.

Genre and setting words (cyberpunk, wuxia, fantasy, noir, sci-fi, period), and a subject that merely looks realistic (people, products, places), describe a world, not a medium. They supply nothing: ask under the style gate.

## Unifying references

When references come from different media, choose one target medium and translate the others into it: a photographed location under a drawn character becomes a painted background with the same layout; a CG character placed in a live-action plate needs matching light, grain, and contact shadows.
