# The card

Read this when you write or fix a card. The card is one JSON object. `scripts/creature_build.py` turns it into every prompt word for word, so the card is the only thing you edit. Three full cards are in `examples/cards/`, their built prompts in `examples/prompts/`.

Text fields are plain English, lowercase at the start (the script capitalises where needed), with no full stop at the end. The script adds the full stops. Never use `< > [ ]` in any field: the check reads them as leftover placeholders.

## Fields at a glance

| Field | Required | Type | Used in |
|---|---|---|---|
| `id` | yes | text: letters, digits, `_`, `-` | file names |
| `world` | no | text | nothing (your note on the world) |
| `concept` | yes | text | sculpt, final |
| `framing` | yes | `chest-up`, `waist-up`, `full-length` | sculpt |
| `angle` | yes | text | sculpt |
| `aspect` | yes | ratio, see below | sculpt, final |
| `body` | yes | text | sculpt |
| `head` | yes | text | sculpt |
| `appendages` | no | list of objects | sculpt |
| `hands` | yes | text with a number or "none" | sculpt |
| `feet` | full-length only | text or null | sculpt |
| `forms` | yes | list of text | sculpt |
| `costume` | yes | list of text, 0 to 4 | sculpt |
| `prop` | no | text or null | sculpt |
| `pose` | yes | text | sculpt |
| `expression` | yes | text | sculpt |
| `human_face` | no | true / false | face step, final |
| `face` | if `human_face` | object | face |
| `materials` | yes | list of 1 to 4 objects | swatches, final |
| `finish` | no | list of text | final |
| `counts` | yes | text with numbers | final |
| `wear` | yes | list of 2 to 3 text | final |
| `giant` | set it | true / false | final (chair line) |
| `scale_note` | no | text | final, giants only |
| `mode` | no | `iphone` (default), `screen_test`, `screen_test_light` | which final to show first |
| `sculpt_models` | no | list of model ids | requests |
| `sculpt_takes` | no | 1 to 4, default 2 | requests |
| `notes`, or any key starting with `_` | no | anything | nothing |

Any other key gets an `UNKNOWN_KEY` warning: it is usually a typo, and the script ignores it.

## Who and how it is framed

- `concept`: one noun phrase: what it is, its size if it matters, its role. It opens the sculpt ("A grey clay sculpt of ...") and the final ("The character is ..."). No colour words: the sculpt is grey. Example: `"a giant gate warden with the head of a saiga antelope, about three metres tall"`.
- `world`: a line on the world the character comes from. It is not written into any prompt. Use it to keep one world's characters consistent.
- `framing`: `chest-up` ("Chest-up bust, cut just below the chest"), `waist-up` ("Waist-up, cut at the hips") or `full-length` ("Full-length, the whole body from the top of the head to the feet, with a little space above and below").
- `angle`: free text after the framing. Usual values: `"front view"`, `"slight three-quarter view"`, `"slight three-quarter view from the front, the camera low"`.
- `aspect`: the final is Seedream 5.5, so the aspect must be one of `1:1`, `4:3`, `3:4`, `16:9`, `9:16`, `3:2`, `2:3`, `21:9`, and every model in `sculpt_models` must offer it too (Recraft 4.1 and Soul 2.0 have no `21:9`). Tall upright bodies fit `3:4`; busts, wide wings and long low bodies fit `16:9`.

## Anatomy (sculpt)

Rules and examples: `references/anatomy.md`.

- `body`: build and support first, then chest, belly, number of arms; for full-length, the support limbs and where the centre of mass sits.
- `head`: eye count and placement, one mouth, snout or beak, nose, ears. If the head is human and the face should come from the donor, say "a human head and face".
- `appendages`: one object per group. The script writes "`count` `name` emerge from `root`, connect through `joint`, and end `end`." (with "emerges / connects / ends" when the count is "one" or "a single").
  - `count`: a number word or digits, "a pair of" or "a single". Never "several".
  - `name`: form + part: `"ribbed horns"`.
  - `root`: one named place: `"the top of the skull just above the eyes"`.
  - `joint`: a noun phrase: `"thick ringed bases"`.
  - `end`: must start with in, at, on, above, below, behind, over, under, just or as: `"in smooth, slightly curved points a forearm's length above the head"`.
  - More than four groups gets a warning.
- `hands`: the number of hands and digits, or `"none; the two feelers do the work of hands"`.
- `feet`: required for `full-length`, null otherwise (a warning fires when feet are set on a shorter frame).
- `forms`: two to four sculpted reliefs, shape only: `"deep rings along both horns"`.
- `pose`: weight, what each hand does, where the head turns. `expression`: one plain state of eyes and mouth.

## Costume and prop (sculpt)

Rules and examples: `references/garments.md`.

- `costume`: up to four pieces, each with cut, layer order, edge and the openings anatomy needs. No colour words. `[]` is allowed for a bare body; with no prop as well, the sculpt gets no costume line and the check warns.
- `prop`: one object, its size, which hand holds it and how, or null. The script adds it to the end of the costume line.

## The face (step 2)

- `human_face`: `true` when the character has a human face, even partly (a woman with a sturgeon crest, a man with a pangolin-scale hood). `false` for animal heads, insects, aliens and any face that is not human. Then step 2 is skipped and the final has no face reference.
- `face`: used only when `human_face` is true.
  - `who`: age, sex and a broad origin, written as a person nobody knows: `"woman in her seventies from the Central Asian steppe"`.
  - `skin`: texture and marks: `"sun-darkened weathered skin with visible pores, deep lines around the eyes and mouth and a few dark age spots"`.
  - `hair`: hair, and facial hair if any.
  - `eyes`: shape, colour and brows.
  - `shirt` (optional): default `"dark grey t-shirt"`.
- The face is synthetic. Never name, describe or match a real or famous person. The check stops on "looks like", "resembles", "celebrity", "famous", "actor" and similar words.

## Materials (steps 3 and 4)

Rules, archetypes and the world library: `references/materials.md`.

- `materials`: one to four objects, the dominant body surface first. Each one is one swatch and one line of the final.
  - `name`: a short noun phrase: `"pale saiga winter fur"`. Two swatches cannot share a name.
  - `swatch`: one sentence on the structure of the material.
  - `colour`: one sentence of plain colour.
  - `where`: the zone in the final and where it ends: `"the robe, its collar and its cuffs"`.
  - `ref` (optional): the job id or URL of a swatch that already exists, for example one shared by the whole world. `--requests` then skips that swatch and puts the id in the final's references. The prompt text does not change.
- `finish`: one sentence per part that has no swatch: `"the chain is rusted iron"`.
- `counts`: one sentence with every count, repeated in the final next to the sculpt. Each appendage group should appear in it; a warning names any that does not.
- `wear`: two or three concrete, located marks: `"one scute above the left ear is chipped"`.

## Scale and photo

- `giant`: `true` adds "An ordinary white plastic chair stands beside the character for scale" before the photo block. Use it for anything clearly bigger than a person. Leave it `false` for person-sized and smaller characters. Not set gives a warning.
- `scale_note`: joined to the chair line for giants: `"the seat of the chair reaching just below his knee"`.
- `mode`: the photo you show first. The builder always writes all three finals (`final_iphone`, `final_screen_test`, `final_screen_test_light`); `--requests` lists iphone (3 takes) and screen_test (2 takes).

## Requests

- `sculpt_models`: any of `seedream_5_5`, `recraft_v4_1`, `soul_2`. Default: all three, which alternates the models in one batch.
- `sculpt_takes`: takes per sculpt model, default 2.

## Minimal card (no human face, not a giant)

```json
{
 "id": "moth_lamplighter",
 "concept": "a moth the size of a child, lamplighter of a night market",
 "framing": "full-length",
 "angle": "slight three-quarter view",
 "aspect": "3:4",
 "body": "a small upright body on two thin legs, a round furry thorax and a short soft abdomen; the weight sits over both feet",
 "head": "a round moth head with two large round eyes on the sides and two short curled mouthparts",
 "appendages": [
  {"count": "Two", "name": "broad feathered antennae", "root": "the top of the head between the eyes", "joint": "thin segmented stalks", "end": "in wide comb-shaped fans above the head"},
  {"count": "Four", "name": "folded wings", "root": "the upper back, two on each side", "joint": "short stiff wing bases", "end": "in rounded tips just below the knees"}
 ],
 "hands": "two small hands, each with three thin fingers",
 "feet": "two narrow feet, each with two hooked toes, flat on the floor",
 "forms": ["dense fuzz on the thorax", "fine veins across the wings"],
 "costume": ["a short canvas apron tied at the back below the wings"],
 "prop": "a long brass lamp pole held upright in the right hand, its foot on the floor",
 "pose": "standing still, the left hand hanging at the side, the head tilted toward the camera",
 "expression": "calm, the mouthparts curled",
 "human_face": false,
 "materials": [
  {"name": "moth wing scales and fuzz", "swatch": "Dense soft fuzz and rows of tiny powdery wing scales, a few rubbed bare", "colour": "Dusty grey-brown with a faint cream band", "where": "the head, body, antennae and wings, ending at the apron edge"}
 ],
 "finish": ["the apron is stained canvas", "the lamp pole is dull brass"],
 "counts": "it has two legs, two three-fingered hands, two large eyes, two antennae and four wings",
 "wear": ["the wing tips are frayed", "lamp soot darkens the apron"],
 "giant": false
}
```
