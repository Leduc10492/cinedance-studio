# Project workflow (multi-scene films)

Use this module when the user is making a multi-scene film or series rather than a single clip: several scenes share characters, locations, and a look, and finished shots are assembled in an edit. A single prompt or a local edit does not need it.

`cinedance-direct` builds each clip with `cinedance-scene` from its own spec; a film shares one `bible.json`. This module adds the layer around it: assets before prompts, and takes and joins after prompts.

## Stage 1 — Build the assets before any scene prompt

1. **Style first.** Settle medium and look (the style gate) before any asset: every picture is made in that look. For a look the user cannot name, offer Higgsfield's Atlas master prompts as candidates, or describe two or three concrete options.
2. **Characters.** One sheet per person who speaks or acts on screen: a face close-up and the full figure from the front and the back, one costume. Make it with `cinedance-character` (Higgsfield's `/character-sheet` workflow through the connector). A non-human character with a sculpted, photographed body: `cinedance-creature`. A new state of the costume or the face (wet, wounded, older) is a look made from the approved sheet, never a fresh sheet.
3. **Locations.** One location card per place, hour and state: `cinedance-location` (wide, empty, three-quarter view, one motivated light, a line running to a landmark). Another hour, weather or a crowd is an edit of the approved card, one change per edit. The card binds space, materials and light only; shots never repeat its view.
4. **Props.** A picture for each prop the plot turns on or that returns, with its count and design; a prop with text on it carries the exact words in its picture prompt.
5. **Optional looks on the references.** An anamorphic lens on the location card (Anamorphic Lab, see `cinedance-lens`), or log references for grading later (`cinedance-log`). Both are applied to the card, then every shot is made from it.
6. **Register names.** Name every approved asset with the convention in `asset-references.md`, record it in the project file and in the spec's `references` with `status: approved`.

Asset prompts are still-image prompts; write each as its own block, never inside a motion prompt.

## Project file

Keep one file per project: `cinedance-runs/<project-slug>/00-project.md`. Scene runs live beside it as `cinedance-runs/<project-slug>/<scene-slug>/`. It holds:

```text
## Look
<approved STYLE PREFIX, verbatim; when none is approved yet, ask the user for medium and look before the first scene>

## Asset registry
| Name | Class | What it controls | State window | Status (approved / pending) |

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
