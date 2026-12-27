# The card spec

`scripts/card_build.py` reads one spec or a list of specs (JSON) and writes one card per spec. Slots are phrases without a closing full stop; the script adds the sentence around them. Every slot is written in positive words, names things and places (never a person), carries no lettering and uses only film and stills-photography words: the viewpoint is "the viewpoint" (the script writes "the camera" and "the lens" in a slot as "the viewpoint"), never a lens value. Built examples, one per kind: `specs.json`.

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
| `light` | the one source: `name` (short, for the halation), `colour`, `from` (direction and height), `covers` (what its pool or beam lays on), `dark` (what stays dark); optional `source` (the long name), `quality` (default "hard"), `bounce`, `falloff` | `{"name": "the window", "colour": "cold blue-white", ...}` |
| `air` | haze, mist, steam, dust, rain: one sentence | `"a thin steam from the kettle hangs under the ceiling"` |
| `palette` | three to five colours | `["slate blue", "faded green", "dull red", "warm cream"]` |
| `mood` | three words | `"Cold, early, quiet"` |

## Optional
| field | default and use |
|---|---|
| `region`, `era` | where and when; a decade or century era reads "a real 1930s {place}" (left out when the place names it); any other era ("today", "from the early 2000s") is a clause of its own after the place |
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

## The script refuses
A missing field, a field of the wrong type (light as text, `also_empty` as one string, `mm` as "24mm"), an id that is not a plain file name, a file that is not JSON, an unknown kind or style, a palette outside three to five colours, an empty landmark list, a source "behind the camera", another world without `what`, several lamps named in `covers`, `view.form` on an interior (a narrow interior along a line is kind `passage`), an edit that names two changes. The lint then fails a card that misses a sentence it needs.

## The script warns
A white place by day (snow, whitewash, salt, clouds): it comes back high-key. A long cabin (bus, trolleybus, tram, train, carriage, van, campervan, ambulance, limousine, airliner): it comes back down the aisle in about half the draws. A corridor, catwalk or aisle written as a street, room or hall: kind `passage`. `closed: false` inside a hull. A place named by a thing ("the boot room", "a flower shop", "a bookstore"): the image model draws the thing; name the place without it, or put the thing in a slot on purpose.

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
