# Garments and props

Read this when the card has `costume` pieces, a `prop`, or anatomy that passes through clothing.

## What the sculpt fixes

- Costume and props are sculpted in step 1, in the same grey clay as the body. Their shape and construction are fixed there.
- The final keeps the costume and props exactly. It only adds colour, material and wear.
- So `costume` and `prop` describe cut, layers, openings, edges and grip. Colour does not go here.
- If a garment is wrong on the sculpt (fused into the fur, covering a root, no opening for the tail), fix the card and redo the sculpt.

## Costume pieces in the card

- `costume` is a list with one entry per piece. Four pieces at most. The check fails at five.
- For an unclothed character, write one entry such as "the whole body left bare". With an empty list and no prop, the sculpt gets no costume line and the check warns (COSTUME_EMPTY).
- Each entry says what the piece is, its cut, where it sits, its edge or closure, and how anatomy passes through it.
- Give the layer order inside the entry: "open at the front over a felt tunic", "strapped on top of the saddle-cloth".
- One entry may say what stays bare: "the shaggy forearms, lower legs and hooves left bare". It uses one of the four slots.
- Things strapped to the body (a message case, a quiver, a pouch) are costume pieces, not the prop.
- Describe only pieces inside the frame. Chest-up: collars, hoods, capes, necklaces. Waist-up: add sleeves, cuffs, belts, sashes. Full-length: add hems, trousers, footwear.
- Good: "a long sleeveless lamellar coat of overlapping riveted steel plates laced with rawhide, open at the front over a felt tunic and reaching the knees".
- Bad: "cool tribal armour". No cut, no layer, no edge.

## Garments are separate made objects

- Each piece is manufactured. Give it seams, hems, cuffs, collars, laces, rivets or buckles where they help.
- Give one or two construction landmarks per piece, not a full inventory.
- There is a visible edge where the garment ends and the body continues.
- There is a small gap where cloth leaves the body. It presses the body only where it touches, such as a strap pressing into fur.
- The folds of the cloth are separate from fur clumps, scales and skin folds.
- Keep one style family across all pieces.
- No ornament that reads as a second face or an extra limb, such as a mask on a belt or an empty hanging sleeve.

## Where anatomy crosses the costume

Every crossing gets an exact place, a built edge (bound, reinforced or shaped) and an opening type. The root stays visible.

| Anatomy | Construction |
|---|---|
| tail | a reinforced slit or a bound opening at the back of the coat or trousers, the tail rising out of it from its root |
| horns, ears | hood or helmet openings shaped around the horn bases or the ear roots |
| wings | an open back or gussets; shoulder seams and straps kept clear of the wing roots |
| crests, gills, neck spines, neck membranes | the collar sits below them or opens around them |
| shell or carapace | straps routed around the shell rim or through channels; a harness rather than a garment |
| extra arms | one armhole or sleeve per arm, each with its own seam |
| legs with a raised heel | trousers cut with room at the hock, or gaiters that stop above it |
| many legs | a saddle-cloth or harness on the back, the straps passing between named legs |
| tentacles | bands or rings, no sleeves |

Examples from working cards:
- A scute row on the neck: "a tall stiff standing collar that opens at the back of the neck around the scute row".
- Barbels under the chin: "a necklace of rough salt crystals on a braided cord, lying below the barbels".
- Eight legs: "a brass message cylinder strapped on top of the saddle-cloth with two leather straps that pass under the abdomen between the legs".

## Footwear

- Build footwear from the foot outward: digit count, how the foot stands, sole width.
- Hooves: a hoof boot with a split toe, or bare hooves. Claws: open-toe sandals or wraps. Pads: soft wraps with the toes free. A raised heel: a shape that keeps the heel raised.
- If footwear would hide or contradict the foot, leave the foot bare and say so. The saiga warden keeps bare hooves.
- Chest-up and waist-up frames have no feet, so the card has no footwear.

## The prop field

- One prop, or null. The script adds it to the end of the costume line in the sculpt.
- Say what it is, its size against the body, which hand holds it, where the hand grips it and where it rests.
- Good: "a ship's anchor as tall as his chest, held by its shank in the right hand, its flukes resting on the floor beside the right hoof".
- Good: "a heavy bronze seal the size of a fist, held upright in both hands at the waist, its square base toward the camera".
- Bad: "holding a weapon".
- The hand in `pose` matches the hand in `prop`. The other hand has a job too: hanging open, resting on a belt.
- The grip fits the hand: a four-fingered hand closes four fingers around the shank.
- The prop stays clear of the face and of every root.
- The prop is an object, never a second creature: no pet, no rider, no doll with a face.
- The chair beside a giant is not a prop. The script adds it to the final when `giant` is true.

## Colour goes to swatches or finish

- The sculpt is grey clay. Colour words in `costume` or `prop` reach the sculpt and the script warns: red, gold, golden, rust, rusted, dark, pale, white and others.
- Material names that explain construction are fine: felt, riveted steel, rawhide laces, leather straps, a brass cylinder.
- The main costume material gets a swatch: `name`, `swatch`, `colour`, `where`. The card has one to four swatches in all, shared with the body.
- Everything without a swatch gets a line in `finish`: "the chain is rusted iron", "the tunic and the sash are faded wine-red felt with dull gold stitching".
- The swatch `where` names the pieces with the same words as `costume`: "the robe, its collar and its cuffs".
- Wear on the costume goes to `wear`, two or three concrete marks: "the felt is rubbed thin at the cuffs". Not "battle-worn".

## Role and profession through what is seen

- Role, profession, prop and backstory are allowed. Only what is visible goes into the prompt.
- The `concept` names the role in a few words. The costume and the prop show it.
- Good: "gate warden" shown by a lamellar coat, an anchor chain across the chest and an anchor held by the shank.
- Good: "keeper of the khan's seal" shown by a bronze seal held in both hands.
- Bad: "a former sailor who lost his ship in a storm and now guards the gate in grief". Nothing in it can be seen.
- One role per character, shown by two or three objects, not ten.

## Phrase it positively

- Write the construction you want: "the coat opens at the back around the tail root".
- Do not write warnings such as "no clothing clipping" or "no fused fabric".

## Final check

- Four costume pieces at most, one prop at most.
- The layer order is physically possible.
- Every crossing has a place, an opening and a built edge.
- Footwear matches the feet, or the feet are bare.
- No colour words in `costume` or `prop`.
- Every costume material is in a swatch or in `finish`.
- The prop's hand matches the pose.
- Nothing covers the face or hides a root.
