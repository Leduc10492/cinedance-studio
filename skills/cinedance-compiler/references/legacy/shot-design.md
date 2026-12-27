# Design stage

Use this stage in DIRECT MODE: the user gives an idea, mood, story fragment, product, or reference without a committed shot plan, or explicitly asks for shot design. In COMPILE MODE, use it only for a gap the user left open or delegated.

The design stage produces a **design draft**: a plain shot-by-shot description of what a real camera records, written in natural language under the few headings listed in step 6. It is not forced into the full section template. D3 and D4 refine it afterwards, only by subtraction and targeted repair (see the main skill).

Work in this order. Each step decides what the next one may write; never reverse the order to make a shot contain everything it "should" say.

## 1. Read the intent

Extract from the request and active references: the subject, the situation, the feeling the audience should have, the use (story scene, ad, mood piece, test), and every fixed fact (dialogue, duration, medium, references, ending).

Fill only what is missing with neutral defaults: about 8 to 15 seconds per generation; 1 shot for a mood or single gesture, 2 to 5 for a story beat, reveal, product film, or action. The prompt language is always Simplified Chinese. Record defaults in the brief; they are not added to the delivery, which is the prompt alone.

Medium and look are never defaulted: when the input does not supply them, ask under the style gate in `style-prefix.md`. Settle a missing medium before designing (it changes motion, camera grammar, and performance amplitude); when only the look is missing, the design stage may continue while the question is open. The draft is delivered only after the answer.

## 2. Find the dramatic spine

Write internally: the one dramatic question, the turn (the single moment something changes), and the ending image. Do not invent a resolution the user did not ask for. With no conflict, the spine is a change of state. `craft/coverage-patterns.md` lists proven ways to cover common situations; use it to pick an approach, not as a template.

## 3. Build the spaces

Before any camera, picture each location as a real room or place and decide, internally:

- its rough shape and the walls or edges that matter
- openings and their exact type: door, casement window, skylight, blackout curtains, blinds. A window with blinds is never later opened like a curtain
- the furniture and props the action touches, and where each one stands
- what can actually be seen through each opening from where the characters are (a skylight shows sky, not a harbor)
- where the light comes from and which way it falls

Keep this map. Every later shot must agree with it. If location images or plates are supplied, they are the map.

## 4. Place the camera, then describe the frame

For each shot, decide in this order:

1. **Purpose:** the one thing this shot tells the audience that the previous one did not.
2. **Camera position:** where the camera physically stands in the space from step 3, how high, which way it points, and the lens: one block from the field-of-view library in `camera-optics.md`, chosen by content type. It must be a place a camera could really stand.
3. **What the frame contains:** derive it from the position. Name what lies between the camera and the subject: if a curtain, wall, or object is in the way, the camera is in the wrong place. Objects keep their real size at that distance; a wall calendar does not fill half the frame of a shot of a man across the room. A surface state that changes during the clip (a coat getting soaked, a face getting dirty, a wound) is written here, in the shot where it is visible and at a size where it can be read, never in the `STYLE PREFIX`.
4. **The action:** one dominant change. Give the start state, what happens, and the end state. Say which way each person faces relative to the camera (toward it, back to it, profile toward screen left or right) and, when they move, where they are going (out of the shop, toward the bus stop on screen right). When a prop matters, say what each hand holds. Write every position against a concrete reference (店里靠门的伞架, 门外右侧的墙根); avoid two-way words such as 门内、里面、旁边 that let an object sit inside something it cannot.
5. **Performance:** in one or two sentences inside the shot, what the character is trying to do and the one visible sign of it at the moment that matters (「朝门口瞟了一眼，像在确认楼下没人听见」). Use `performance.md` for the full acting-task form only when it is called for there.
6. **Light and sound:** the lighting lock (`lighting.md`: the source the audience would believe, its direction, the camera's side, the lit and shadow sides, exposure priority), and the one sound tied to the turn. Avoid a light change the story does not need; when one stays, every later shot that shows that light states the new state.

**One shot, one piece of information.** When the audience must see both who looks and what is seen, cut: the person looking, then the thing seen from their point of view (an insert or POV shot), then the reaction. Do not combine a face and a distant object in one frame with a large foreground object or a focus pull to save a cut. A foreground element, when used, is an edge sliver, not half the frame. This rule is about joining a looker to a distant thing seen. An over-the-shoulder shot, a subject partly hidden for suspense, or a rack focus between two near planes is fine when it is the shot's one piece of information.

Consult `craft/lens-and-movement.md`, `craft/light-and-color.md`, `craft/environment-atmosphere.md`, `craft/medium-grammar.md`, `craft/editing-rhythm.md`, and `craft/sound-design.md` only for a choice that is open. Never stack a menu.

## 5. Check the draft as a camera crew would

Revise until each answer is yes:

- **Physically possible:** every camera position exists in the space; nothing blocks the lens unless intended; every sight line is possible from where it is taken.
- **Consistent:** openings, props, light direction, and screen left/right agree with the space and with the shot before.
- **Readable:** each shot carries one piece of information; looks and their objects are joined by cuts, not by composites.
- **Hook and landing:** the first frame is interesting; the last frame holds long enough to read. Each shot is long enough for its one change to start, happen, and settle; a spoken line plus two actions does not fit a two-second shot.
- **Contrast and motivation:** consecutive shots differ in size or angle; every camera move has a reason, otherwise the camera holds.
- **Specific:** each shot has one concrete, plausible detail instead of generic cinematic filler.
- **Executable:** no long multi-move choreography in one shot, no fine hand work in a wide frame, no readable text, no crowd of distinct faces; durations add up. As a rough budget, allow about 1.5 to 2 seconds for each separate action of the body: walking somewhere, taking or putting down an object, pushing a door, squatting, standing up, exiting. A continuous chain on one object (open the umbrella, lean it, let go) counts as one or two; gaze shifts and small reactions do not count. A shot well over budget is a warning to trim. It is a blocking problem only when the actions are independent and compete for the same hands or the same seconds, or when a generation has already failed there.
- **Prop handoffs:** after a prop is given away, put down, or dropped, the next shot that shows that person states what their hands hold now and how the loss shows (rain straight on hair and shoulders, empty arms swinging); a release in the earlier shot is not enough. Later shots name the prop only at its new place. An absence (no umbrella, empty hands, getting wet) must be shown in a shot close enough to read it: in a wide shot the giver is a small figure and the model fills in the default prop, so keep the giver out of the wide shot that features the prop, or show the absence in a closer shot first.
- **Misreading:** for each shot, picture the image a video model has most often seen for this wording and staging. Where it differs from the intent in direction (coming in or going out), ownership (who holds the prop), count, or an object that appears, rewrite with the explicit state. Typical traps: a camera facing a door with a person beside it reads as someone coming in; a hand or bag raised over the head in rain reads as an umbrella; 「从门内拿出」 reads as reaching through a closed door; a prop that left a character and is named again in a later shot tends to come back into their hands.
- **Diagnosis:** every row of `03-diagnosis.md` is resolved, including those marked 「设计后再查」, with its lock in a named shot.
- **Restraint:** nothing added only to look rich.

## 6. Write the design draft

Write the draft as the generation prompt in its natural form, body in Simplified Chinese, in this order:

- `SCENE CONTEXT`: what the clip is about, from the spine in step 2: who and where, the situation, the turn in stages, how it ends (written as `prompt-finalization.md` describes)
- `SHOT 1`, `SHOT 2`, … each in the order the three order rules set: an approximate time range (rhythm allocation, not frame-accurate; give it to every shot), shot size; who is where from the first frame (landmark anchor, facing relative to the camera, gaze, direction of travel, what each hand holds); the lens block; camera position, height, and path; the action; inline performance; the lighting lock; material and atmosphere; the ending state
- `STYLE PREFIX`, built from the user's style inputs under `style-prefix.md` (the only home for style), after the shots
- `AUDIO`: ambience, key sounds, exact dialogue with its timing rules, music or no music

Do not describe the space as a separate map in the prompt unless the shots cannot be understood without it; the shots show the space through what each camera sees. Hand the draft to D3.

## Typical failures this stage prevents

- a frame assembled from required information instead of from a camera position (half a calendar, half a man)
- a camera on the wrong side of a curtain, wall, or window
- a sight line the space does not allow (a harbor seen through a skylight from a bed)
- an opening that changes type between shots (blinds, then curtains)
- the whole story crammed into one shot with five actions
- every shot a medium shot with a slow push-in
- the turn in the first second, leaving the model to drift
- a mood board instead of a scene: many adjectives, no subject, no change, no ending
- a person leaving through a door who renders as arriving, because the shot never says they face away from the camera and walk out
- a prop given away that reappears in the giver's hands or over their head, especially when the giver is a small figure in a wide shot
- a light change in one shot (lights switched off) that later shots and the `STYLE PREFIX` contradict
- an object fetched 「从门内」 that renders as a hand passing through a closed door
- five actions written into a five-second shot, so the model reorders or merges them
