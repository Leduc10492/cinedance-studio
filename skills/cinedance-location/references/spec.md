# The card spec

`scripts/card_build.py` reads one photographic spec or a list. Use English phrases. Describe the map with concrete landmarks and choose the capture separately. A master is unoccupied. Use the [art and coverage guide](art-direction.md) for a full example. The aspect ratio is a tool setting.

## Art and continuity

- The default finish is scenecraft. Old map-only inputs derive an automatic treatment. For new designs fill art. Explicit "finish":"legacy" reconstructs 1.6 wording from an original spec without art. Never blend both finishes.
- art.register selects narrative, editorial, action, performance or empty. art.lens accepts anamorphic, spherical or neutral. art.grain accepts fine, strong or clean. art.intent names the first and second visual focus. art.night is open or practical only on night cards. Use key=night for a night scene with ambiguous time wording.
- art.planes names three distinct real planes, near to far. art.materials is a list of surface and response pairs. art.accents is a list of colour and source pairs. art.details is a list of text, distance_ok, motion_ok, light_ok and optional fallback. False removes the detail or replaces it with the visible fallback. Each object must belong to the map. Reserve legacy traces for existing inputs.
- The two layers share one geometry, one set of routes and one physical key. No exposure or optics change may relocate an opening or add a light. For an approved new angle use coverage.py. For a single edit use the edit spec only.

## Required
| field | what goes in | example |
|---|---|---|
| `id` | file name of the card | `"back_kitchen_dawn"` |
| `kind` | `room`, `hall`, `passage`, `street`, `exterior`, `nature`, `other_world`, `vehicle` | `"room"` |
| `place` | the place as a noun phrase, without "a real" | `"lived-in narrow kitchen at the back of a brick terraced house"` |
| `hour` | when | `"at dawn in late autumn"` |
| `weather` | weather or the state of the air outside | `"the window misted"` |
| `left`, `centre`, `right` | the things in each part of the frame, with sizes in metres (room and hall: see below) | `"the old white gas cooker with a steel kettle"` |
| `landmarks` | a list: the ways in and out, routes and landmarks the scenes use; at least one door, gate, path, steps, lane, road, opening or archway | `["the back door to the yard", "the sash window"]` |
| `light` | the one source: `name` (short, for the halation), `colour`, `from` (direction and height), `covers` (what its pool or beam lays on), `dark` (what stays dark); optional `source` (the long name), `quality` (describe the actual quality), `bounce`, `falloff` | `{"name": "the window", "colour": "cold blue-white", ...}` |
| `air` | visible air and depth. Add steam or fog only if motivated | `"a thin steam from the kettle hangs under the ceiling"` |
| `palette` | three to five colours | `["slate blue", "faded green", "dull red", "warm cream"]` |
| `mood` | three words | `"Cold, early, quiet"` |

## Optional
| field | default and use |
|---|---|
| `region`, `era` | where and when; a decade or century era reads "a real 1930s {place}" (left out when the place names it); any other era ("today", "from the early 2000s") is a clause of its own after the place |
| `traces` | Optional list of up to three visible signs of use on existing surfaces. Example: `["the red tabletop has faded at the edge nearest the two chairs", "a narrow chalky line follows the lower rim of the sink"]`. Use one descriptive sentence per item. Keep routes and prop counts unchanged. Omit on pristine surfaces and in edit specs. |
| `ground` | floor or ground word by kind (`floor`, `asphalt`, `ground`) |
| `focus` | the first landmark; a vehicle: what the view looks toward (`view.toward`), never the open door the camera stands in |
| `clear`, `clear_m` | the clear floor between named things and its width in metres |
| `floor` | free-standing things in a room or hall |
| `style` | `natural`; `neon noir`, `retro-futurist`, `pastel`, `sci-fi`, `mythic` take the bold designed palette and their register |
| `register` | by kind and hour; one of: noir chiaroscuro, naturalistic cinematography, restrained prestige drama, intimate domestic realism, monumental atmospheric light, sun-struck naturalism |
| `key` | read from the hour: `night`, `dim` (dawn, dusk, an interior by day) or `day` (an exterior by day) |
| `short` | the place's short name in the closing paragraph ("taxi": "The taxi stands empty and still") |
| `also_empty` | more things the empty place waits for besides its people (`["traffic"]`: "waiting for its people and its traffic") |
| `what`, `built` | another world: what the place is; `built: true` for a built place |
| `closed` | an interior (room, hall, passage, vehicle) closed all round: "its floor, its ceiling and its walls close it underneath, overhead and on every side", then "the outside shows only through {closed}" when it is text (else the windows, portholes or hatches the map names); on by default for a passage inside a hull, ship, aircraft or train (Seedream draws such a space open underneath); `false` turns it off |

## `view`, by kind
| kind | fields |
|---|---|
| room | `short_wall`, `long_wall` (named by what they hold); `left` = the short wall's one or two plain things, `centre` = the long wall's things from the corner ("A by the corner, then B"), `right` = the largest thing at the right edge; `long_side: "left"` mirrors it: the far corner on the right third, `right` = the short wall's things, `left` = the largest thing at the left edge |
| hall | `camera` (where it stands), `short_wall`, `long_wall`, `long_side`; `left`, `centre`, `right` as in a room |
| passage | `camera` (where it stands at the near end), `line` (the passage), `to` (its far end), `side` (the near side, out past the right edge), `other` (the side running away steeply), `over` ("the ceiling"; a keel: "the high girders of the hull"), `third` (the far end's third, `left`); `left`, `centre`, `right` as on frame; for `--plan`: `length_m`, `width_m` (1.2), `ceiling_m` (2.2), `side_m` (how far off the centre line a side set-up stands: a doorway, a bay, a girder beside a catwalk; `width_m`/2 + 0.8) |
| exterior | `camera`, `anchor` (the near corner on the right third), `run_left` (the front that runs away), `run_right` (the side), `off` (the line the angle is measured from) |
| street | `camera`, `line` (the street), `to` (its far end), `side` (the near row that comes toward the camera) |
| nature, other_world | `camera`, `line` (shore, path, river), `to` (where it runs), `side` (what runs away beside it) |
| vehicle | `camera` ("on the pavement"), `door` (the open door), `across` (what the view crosses), `toward` (where it looks) |
| any | `form` (`corner` or `line`; outdoor kinds only), `third`, `enter`, `height`, `degrees` (not a passage), `mm` (20, 24, 28, 32, 35: the card says how many degrees the view takes in, never the mm), `near`, `far`, `haze` |

## Validation

Missing structural data, invalid art settings, unlocated accents, incompatible treatments and conflicting global surface instructions fail. Default advise mode reports taste checks such as palette length, optional scale cues and framing as advice. Under fix those are stricter. Preserve explicit user choices. Old example text is for legacy reconstruction only.

## The script warns
Legacy only: a white place by day can come back high-key. A long cabin (bus, trolleybus, tram, train, carriage, van, campervan, ambulance, limousine, airliner): it comes back down the aisle in about half the draws. A corridor, catwalk or aisle written as a street, room or hall: kind `passage`. `closed: false` inside a hull. A place named by a thing ("the boot room", "a flower shop", "a bookstore"): the image model draws the thing; name the place without it, or put the thing in a slot on purpose.

## The edit spec
A spec with `base` and `change` builds the edit prompt for a second state of a card, word for word: "Keep everything exactly: the geometry, the viewpoint, the width of the view, {the light}, the materials and every thing in its place. Change only {change}: {what}. The {short} stays empty."

| field | use |
|---|---|
| `id`, `base` | the edit's file name; the base card's id (attach that picture) |
| `change` | the ONE thing that changes: "the hour", "the weather", "the state of the lounge after the storm", "the crowd"; two things are two edits, the second on the first one's card |
| `what` | what changes, in positive words, with the things of the base card by name |
| `light` | the base card's source ("the instrument board"): "the light of the instrument board"; an hour change keeps "the direction of the light" and may bring the new hour's source |
| `short` | the place's short name for "The {short} stays empty." |
| `crowd` | `true`: the crowd version (adults at their own business), no "stays empty" |
| `new_light` | `true`: the change brings a source (lightning in a storm); otherwise the lint fails a new lamp, lightning, daylight or fire |
