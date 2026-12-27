# Materials and swatches

## When to read

Read this before you fill `materials`, `finish` and `wear` in the card. Read it again when a final shows a surface nobody asked for, a material spilling onto the wrong zone, or a clean, plastic look.

## How materials work in this pipeline

- **Step 1, sculpt.** One uniform matte grey clay. It fixes silhouette, pose, costume and the sculpted shape of each surface through `forms`: scute ridges, hanging fur clumps, riveted plate edges. `forms` holds shape only. The script warns when a colour word reaches the sculpt.
- **Step 3, swatches.** One square macro photo per material (Soul 2, 1:1), one to four per character. The script wraps your text: "Macro photograph of `name`, the material filling the whole square frame edge to edge, seen straight on. `swatch`. `colour`. Direct flash ... Only the material, with no animal, no object outline, no background and no text."
- **Step 4, final.** The references go in a fixed order: Image 1 sculpt, Image 2 face (only with a human face), then the swatches in card order. Each swatch gets one line: "Image N is `name`: copy this material onto `where`."

So the work splits three ways. The sculpt carries shape. The swatch carries material and colour. The `where` line carries the zone. The final then has a material to copy instead of one to invent, so the swatch must look like the material you want, and the `where` must say exactly where it goes.

## Choosing one to four materials

Pick in this order and stop when the frame is covered:

1. **The dominant body surface.** One surface family covers most of the body: fur, hide, scutes, chitin. It is always swatch 1.
2. **The main costume material.** The largest fabric or armour area: a felt robe, a coat of riveted plates.
3. **A small accent that carries the world.** Salt crystals, a stone, wax, bone beads.
4. **A second body surface, only on a bounded zone.** Wing membrane, a shell, a mane. Use the fourth slot only when that zone is large in frame.

Every character has at least one swatch. A second body surface family needs a named, bounded zone; it never shares the body evenly with the first.

Everything else goes to `finish`, one sentence each. Use `finish` for metal props, small parts, the colour of a chain, horn colour, straps and tassels, and a second fabric that is small in frame. Pattern: "the `part` is `material`, `one colour or detail`".

- "the seal is dark bronze with green patina in its recesses"
- "the horns are translucent amber horn, darker in the rings"
- "the straps are dark leather and the tassels are tarnished gold thread"

Rule of thumb: a surface gets a swatch when it is large in frame or carries the character's identity. A small or plain surface gets a `finish` line.

## Writing the four fields

**`name`** is a short noun phrase: material plus source or state, lowercase, no article, no full stop, two to six words. It is read twice: after "Macro photograph of" and after "Image N is".

| Good | Bad | Why bad |
|---|---|---|
| pale saiga winter fur | fur | too generic to copy |
| rusted riveted ship steel | the warden's armour. | an object, an article, a full stop |
| camel-spider cuticle | chitin and bristles and leather | three materials in one swatch |

**`swatch`** is one sentence about the structure of the material, as the swatch photo shows it. Name the units and their arrangement, one mid-scale structure, one fine-scale structure, and one response word (dry, matte, satin, waxy, damp). Wear that belongs to the material itself goes here too: chipped edges, flaking rust. No body parts, no animal, no object outline, no lighting.

- Good: "Rows of pale diamond-shaped bony scutes, each with a raised central ridge and worn, chipped edges, set in rough skin with a fine sandpaper grain."
- Good: "Long dense winter fur in loose clumps, thick woolly underfur showing at the roots, a few coarse guard hairs."
- Bad: "A close-up of the warden's shoulder covered in fur." This describes an animal and an object, not a material.
- Bad: "Highly detailed realistic fur texture." The script rejects both quality words, and nothing in it can be copied.

Some swatches in the source recipe show an object on a background: a fly, a geode, fangs on a cord. This template asks for the material edge to edge, so write about the surface, never the object.

**`colour`** is one short sentence of plain colour: a base, a second tone, and where the change sits. The response word goes here if the swatch sentence has none.

- Good: "Sand yellow to rusty tan, darker at the joints." / "Ivory scutes on ash-grey skin, slightly wet."
- Bad: "Rich earthy tones like a desert sunset." A metaphor gives the model nothing to match.

**`where`** names the zone in the final. It starts with "the", stays lowercase, has no full stop and does not repeat "onto" (the script writes it). It names the parts and the border where the material ends. Keep it under about 25 words; the script warns when a final passes 330 words.

- Good: "the scute rows and the grey hide on the head, neck, shoulders and the backs of the hands, ending at the hairline of the face"
- Good: "the robe, its collar and its cuffs"
- Bad: "everywhere" or "the body". Both overlap the costume and the face.

## Zones and borders

- **Every `where` names where it ends.** Use a readable border: the hairline, the jaw line, a fur part, a scale margin, a shell lip, the base of a horn, a cuff, a hem, a collar, a seam, a strap. A costume piece ends itself; a body surface needs the border written out.
- **Zones do not overlap.** One area of the body gets one material. If two `where` lines both claim the forearms, rewrite one of them.
- **A deposit is a narrow band on top.** Salt, dust, frost or mud may sit over another material only on a named band: "the hooves, the hem of the coat and the fur tips on the lower legs".
- **The human face belongs to the face reference.** With `human_face`, Image 2 owns the skin, eyes, brows and age of the face. Every body material stops before it: write "ending at the hairline of the face", "stopping at the jaw line" or "up to the ears".
- **Describe each border once,** from one side. The sculpt already holds the edge; the `where` line only names it.
- **Colour changes inside a zone** go in `colour`. A short note may close the `where` line ("with darker reddish-brown jaw tips"); anything longer goes to `finish`.

## Archetypes: what to put in the swatch sentence

| Material | Units and arrangement | Fine structure and response |
|---|---|---|
| Short dense fur | one lay direction, small clumps, varied tip lengths, a part line | fine strand variation, dry, soft sheen |
| Long or winter fur | loose hanging clumps, woolly underfur at the roots | a few coarse guard hairs, dry |
| Feathers | one feather type, overlapping rows in one direction | shaft and vane visible, dry, matte |
| Keratin scales | one shape and size, ordered overlap, darker gaps between rows | fine edge wear, dry or satin |
| Bony scutes | grouped plates with a raised ridge or margin, skin between | chipped edges, sandpaper grain in the skin |
| Chitin | a few hard plates with narrow flexible joints, bristles if the animal has them | fine pits or growth lines (one, not both), satin |
| Moist skin | smooth skin with shallow folds | fine pores or glands, damp |
| Leathery hide | broad folds, callused patches | fine pebbled grain, dry, matte |
| Membrane | thin skin stretched between struts, a thicker margin | sparse veins, light through the thin parts |
| Horn, beak, claw | layered bands in one growth direction | smooth worn tip, rough base, satin |
| Shell | one large plate, a thick rim, sparse growth bands | fine pitting, satin |
| Translucent tissue | one small zone only, structure visible inside | low inner colour, waxy |
| Felt, wool, linen | the weave or the felt fuzz, stitching or embroidery | loose fibres, matte |
| Metal | plates, rivets, seams, old paint | flaking rust or patina, dry |
| Salt, stone, crystal | crystal shape and how the pieces sit | grit between them, dry |
| Wax | drips, layers, a smooth skin | fingerprints and dust in it, waxy |

Horn, claw and small shell parts usually fit a `finish` line. Translucent tissue appears on one zone per character at most.

## World library

A world can share swatches across its characters. The three example cards share "raw salt crystals" and "wine-red felt embroidered with gold thread".

- Generate a shared swatch once and give the same file to every character of the world as a reference.
- Keep its `name`, `swatch` and `colour` identical, letter for letter, in every card, so the built swatch prompt is identical too. Only `where` changes per character.
- Keep a short world list: `name`, `swatch`, `colour`, the swatch file. Copy from it instead of retyping.
- When a world material is small on one character, give it a `finish` line in the same words. The gate warden has "the tunic and the sash are faded wine-red felt with dull gold stitching" and no felt swatch.
- With four slots per character, take the library swatches that cover the most frame area.

## Wear

Perfect surfaces look rendered. The photo block already keeps "dirt and wear left as they are"; `wear` names what that dirt and wear is.

- Write two or three marks; the script rejects fewer or more.
- Each mark is concrete and located: the thing, the damage, the place. "One scute above the left ear is chipped." "The saddle-cloth is frayed at one corner."
- Spread the marks over different zones and put at least one on a material that has a swatch.
- Useful kinds: a frayed hem or corner, felt rubbed thin at the cuffs, rust, missing rivets, a chipped scale or fang, moss in a crack, salt or dust in folds, matted fur.
- Bad: "a weathered look", "battle-worn", "scratches everywhere". None of them names a place.

Material-level wear (flaking rust, chipped scute edges) goes in the `swatch` sentence. Character-level marks go in `wear`.

## Words to avoid and positive phrasing

- The script stops on render and stock words in every prompt: cinematic, realistic, photorealistic, hyperrealistic, masterpiece, award-winning, 8k, 4k, highly detailed, ultra detailed, octane, unreal engine, trending, epic, premium, stunning, beautiful, dramatic lighting, volumetric, bokeh, camera brands and lens numbers. It also stops on the brackets `< > [ ]`.
- Leave out these too, as a rule: glossy, shiny, perfect, flawless, intricate, gorgeous, glowing, and "texture" as filler.
- Leave out shader terms: specular, subsurface, albedo, roughness map, normal map. Do not add "macro", "meso" or "micro" to card text; the template already says "Macro photograph" once.
- Use one response word per material: dry, matte, satin, waxy or damp. Name each property once; "rough" in the swatch does not come back in the colour.
- Say what is there. "Dry matte fur" beats "fur without shine". "The scales end at the hairline" beats "no scales on the face". The template already handles "no animal, no background, no text".
