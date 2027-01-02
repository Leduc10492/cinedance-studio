# Project workflow (multi-scene films)

Use this module when the user is making a multi-scene film or series rather than a single clip: several scenes share characters, locations, and a look, and finished shots are assembled in an edit. A single prompt or a local edit does not need it.

`cinedance-direct` builds each clip with `cinedance-scene` from its own spec; a film shares one `bible.json`. This module adds the layer around it: assets before prompts, and takes and joins after prompts.

## Stage 1 — Build the assets before any scene prompt

1. **Style first.** Settle medium and look (the style gate) before any asset: every picture is made in that look. For a look the user cannot name, offer Higgsfield's Atlas master prompts as candidates, or describe two or three concrete options.
2. **Characters.** Read character-design.md in the character module. Track immutable shape, garment fit/back and present-tense movement or stillness separately. Keep motivation out of still text. Carry observations to acting without adding beats. Use `cinedance-character` and its references/casting.md. For a character request for 影棚布光 or 蓝灰棚 use the single full-length portrait in [studio-lighting.md](../../cinedance-character/references/studio-lighting.md). Keep an existing actor, wait on pending selections and leave scene lighting independent. By default for each uncast live-action role show a Seedcast v2 candidate, pause that role until the user selects a specific image, then use that actor in a neutral Castkit v1 sheet (frontal garment form, complete rear, tight frontal face). Never approve a candidate automatically or register it as the production sheet. Keep approved assets, explicit user layouts and drawn styles. Route a photographed non-human creature to `cinedance-creature`. Derive state changes from the approved identity. Only the single real character enters the shot.
3. **Locations.** Use art-direction.md in the location module. Keep one surveyed space and select material response, depth, night treatment and optical character per approved state. Use `cinedance-location` for a CineDance master card with Scenecraft v2 composition and wear. Keep one physical plan, set of exits and key light per approved state. Derive other views and edits from the master. Separate occupied images and Seedplate v1 texture studies from the clean geography reference. Change hour or weather by editing one variable at a time. Use the card for space, materials and light, without copying its view.
4. **Props.** A picture for each prop the plot turns on or that returns, with its count and design; a prop with text on it carries the exact words in its picture prompt.
5. **Optional looks.** For a separate Anamorphic Lab pass set art.lens to neutral first. For subsequent log work keep a clean source. Never double the optical treatment or bake the cast lighting into the location.
6. **Register names.** Name every approved asset with the convention in `asset-references.md`, record it in the project file and in the spec's `references` with `status: approved`.

Asset prompts are still-image prompts; write each as its own block, never inside a motion prompt.

## Project file

Keep one file per project: `cinedance-runs/<project-slug>/00-project.md`. Scene runs live beside it as `cinedance-runs/<project-slug>/<scene-slug>/`. It holds:

```text
## Look
<approved STYLE PREFIX, verbatim; when none is approved yet, ask the user for medium and look before the first scene>

## Asset registry
| Name | Class | What it controls | State window | Status (approved / pending) |

## Approved visual continuity
Keep the original character tag, silhouette, landmark, costume back/closures, and rest or gesture notes. Record the master, its physical key, plan, surface responses and approved changes. Leave unconfirmed decisions out of the registry.

## Scenes
| # | Scene | Duration | Run folder | Selected takes |
```

Every scene run reads `00-project.md` first: the STYLE PREFIX is copied verbatim and only registry names are used as handles. Update the registry when an asset is approved or versioned.

## Stage 2 — Direct each scene

Each generation has its own spec, chained by `continues`, built together with `film build` (`cinedance-direct`). Design each clip so the edit has material: a clip may be generated several times, and different passages of different takes can be kept. Generate a draft (480p where the platform offers it) and check it before the final.

## Stage 3 — Takes, extensions, and re-coverage

These are generation-side techniques; write the prompt for each, and do not claim a platform feature exists unless the user names it.

- **Multiple takes, selected passages.** One prompt may be generated several times. Tell the user which passages each take is meant to supply (opening, performance peak, exit). Plan join points inside fast motion: a whip pan, a body crossing frame, a hard impact.
- **Re-coverage of a selected take.** Feed the selected video back as the source (for example `@video_1`) and map it with a PROXY MAP: INHERIT the action, positions, timing, and results; TARGET-OWNED only the camera (angles, heights, framing, speed). The spec has no PROXY MAP field yet: write it as the video reference's `duty`.
- **Forward extension.** The next clip of the same scene and place is a link (`extends`, rules §8): its opening is the parent's last frame, it inherits the parent's light and references, and it is sent with the parent's video once that take is chosen.
- **A shot past 30 seconds.** Two overlapping clips joined at their best-matching second: `cinedance-longtake`.
- **Blocking diagram.** A top-down diagram attached as an image controls starting positions only; bind it as staging, never as a camera reference.

## Stage 4 — Edit handoff

After generation, list for the user: scene order, the take and passage selected for each, and each join point. Grading from log takes is in `cinedance-log`; editing and sound mixing are done outside this workflow.
