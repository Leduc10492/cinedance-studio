# Worked examples

All three specs are in `examples/`, each written by `scripts/fight_build.py` 1.6.2 from its exchange cards (`examples/<name>.cards.json`): shots of 2–3 s with one or two events each, ten cuts or more per 30 s, no opener, the size by the beat (`close` for the peak and a blow to the head, 30 % or more of the shots `close`), a 2 s `listen` card close on the one who fell, the handheld camera, `force.on` on the receiver of each close hit shot, `close_word: "texie"` (`dock_fight` also pins `blocking.line_side`, its last card forcing set-up B). The 1.6.1 specs built with the cinedance-scene engine 2.4.1 in Chinese (default) and with `--lang en`, exit 0 (C-CAM on a hit on the place or a grab shot of 2 s, F-SCHEMA for `force.on`); the 1.6.2 specs have not been built with an engine yet. `fight_build.py --check` prints CHECK K-GUARD on them (dock_fight shot 1, garage_trap and courtyard_staff shots 1, 2 and 6: the read 0.8–1.0 s after the cut); see the CHANGES notes of 1.6.0, 1.6.1 and 1.6.2.

## Example 1 · Loading dock (`examples/dock_fight.json`)

EXT. LOADING DOCK, NIGHT. 21 s, 16:9, 9 shots, 8 cuts. Rui (a boxer, about 34) and Dana (a kickboxer, about 29) on wet concrete between pallets and a forklift.

### The design

| Shot | Seconds | Chain | Card |
|---|---|---|---|
| 1 | 0–2 | BOX-H1 | the first attack: guard two steps apart; at 1.0 s @rui steps in and snaps his lead fist at her face, to draw her kick; it lands on her raised forearms, knocks them back to her brow and rocks her weight onto the back foot; `contacts` 1, `firm`, chest, three-quarter on @rui |
| 2 | 2–4 | MT-K2 | at 2.6 s her eyes drop to his front knee; at 3.0 s her rear shin chops the outside of his front thigh, the hips turning over; his front knee dips, the weight onto his back foot, the guard up; `contacts` 1, `firm`, full, three-quarter |
| 3 | 4–7 | BOX-H5 | at 4.4–4.9 s he steps in to punching range; at 4.6 s he rolls under her lead hand; at 5.0 s his lead hook lands on her jaw, the lead heel turning out; her head turns toward the forklift, one step back, the hands back up; `contacts` 1, `firm`, close (a blow to the jaw), three-quarter, on @dana's face (`force.on`) |
| 4 | 7–9 | (hit on the place) | at 8.0 s @dana stumbles back two steps and her back thuds into the side of the parked forklift, the forklift rocking on its wheels; a shot of its own, full |
| 5 | 9–12 | MT-H1 → MT-H2 | at 9.6 s her eyes go to his raised elbow; at 10.0 s a jab into his guard, his guard knocked back (its own reaction); at 10.7 s a cross into the guard, his elbow lifting higher, the ribs open under it; `contacts` 2 (the fight law lets him fall later), `firm`, chest, over @rui's shoulder onto @dana |
| 6 | 12–15 | MT-K3 | the peak: at 12.6 s her eyes stay on his raised elbow; at 13.0 s her rear shin lands across his ribs; he folds around the shin, the elbow clamped to the ribs, his weight tipping toward the pallets; `contacts` 1, `full`, full (a kick), three-quarter |
| 7 | 15–17 | (hit on the place) | the fall in a shot of its own: at 16.0 s @rui's shoulder thuds against the stacked wooden pallets as he goes down to one knee, his palm flat on the wet concrete, and the top pallet slides off and stays there; full |
| 8 | 17–19 | (listen) | the face after the fall: @rui on one knee by the pallets, his palm flat on the concrete, his elbow clamped to his ribs, breathing hard; at 17.4 s his eyes lift to @dana; close on @rui, three-quarter |
| 9 | 19–21 | S3 | at 20.0 s she lowers her hands and steps back once; close, three-quarter |

Distance: spots 1.4 m apart (kicking range); the step in brings him to 1.05 m for the hook. Sizes: close 3, chest 2, full 4 (3 of 9 close).

### Form B

```
FIGHT — @rui, a boxer, against @dana, a kickboxer, on the wet concrete of the loading dock; she wins. One attacker at a time; each attack grows out of the last one's recoil.
CAMERA — handheld and live in every shot, inside the fight, close on each contact; each cut comes after an impact, on the stumble.
DISTANCE — @rui on the pallet side and @dana on the forklift side, about two steps apart, both in guard: his fists high at his cheeks, her open hands at her brow.
PHYSICS — every blow lands with weight at its second; the struck body gives way with the force, head first, then the shoulders, then the hips; the feet keep their contact with the wet concrete and slide a short way; every fall ends on the ground and stays there.

0–2 s · chest, three-quarter on @rui from the side of his jab · @rui → @dana: he wants her to show her kick. At 1.0 s he steps in a half step off the back foot and snaps his lead fist straight at her face, onto her raised forearms: they are knocked back to her brow, her weight rocks onto the back foot.
2–4 s · full, three-quarter on @dana · @dana → @rui: her eyes drop to his front knee. At 3.0 s she pivots on her front foot and chops her rear shin into the outside of his front thigh, her hips turning over behind it: his front knee dips, his weight drops onto the back foot, his guard stays up. Ends: two steps apart.
4–7 s · close, three-quarter on @dana's face · @rui → @dana: he rolls his head under her lead hand, his eyes on her jaw, and takes one short step in off the back foot. At 5.0 s his lead hook swings level around her guard into the side of her jaw, his front heel turning out: her head turns toward the forklift, she takes one step back, both hands back up at her brow.
7–9 s · full, on @dana from the forklift side · at 8.0 s @dana stumbles back two steps and her back thuds into the side of the parked forklift, the forklift rocking on its wheels.
9–12 s · chest, over @rui's shoulder onto @dana · @dana → @rui: her eyes go to his raised elbow. At 10.0 s her lead fist jabs into his raised guard and knocks it back; then her rear fist drives straight into the guard, her rear hip turning over: his elbow lifts higher, the ribs open under it.
12–15 s · full, three-quarter on @dana · @dana → @rui: at 13.0 s her rear shin swings up and lands across his ribs under the raised elbow, her standing heel turning toward him: his trunk folds around the shin, the elbow clamped to the ribs, his weight tipping toward the stacked pallets.
15–17 s · full, low on @rui · at 16.0 s @rui's shoulder thuds against the stacked wooden pallets as he goes down to one knee, his palm flat on the wet concrete, and the top pallet slides off onto the concrete and stays there.
17–19 s · close, three-quarter on @rui · @rui kneels on the wet concrete by the stacked pallets, one palm flat on the ground, his elbow clamped to his ribs, his breath coming hard; at 17.4 s his eyes lift to @dana standing over him.
19–21 s · close, three-quarter on @dana · @dana → @rui: at 20.0 s she lowers her hands to her chest and steps back once (the fight is hers). Ends: @dana in guard over @rui, who kneels with one palm on the ground.
```

## Example 2 · Parking garage (`examples/garage_trap.json`)

INT. PARKING GARAGE, NIGHT. 18 s, 9:16, 8 shots, 7 cuts. Tomas (about 40) blocks Mei (about 31) between two parked cars.

### The design

| Shot | Seconds | Chain | Card |
|---|---|---|---|
| 1 | 0–2 | BOX-H6 | the first attack: an arm's length apart, her open hands at her chest; at 1.0 s @tomas swings his right fist from the shoulder at her head; her left palm meets his forearm and pushes it past her ear, his weight carried forward onto his front foot; `contacts` 1, `firm`, chest, three-quarter |
| 2 | 2–5 | BOX-H3 → T1 → H1 | at 3.0 s his rear straight comes and her rear palm presses his forearm down across his body (one clause, a press, not a blow); at 3.6 s her lead fist goes straight through the opened line into his chin; his head snaps back, the pinned arm low; `contacts` 1, `firm`, close (a blow to the chin), three-quarter, on @tomas's face (`force.on`) |
| 3 | 5–7 | (no code) | at 6.0 s his right hand clamps her lead wrist; a grab card with no blow words, built as `confront` with the grip's weight; chest, three-quarter |
| 4 | 7–9 | (no code) | at 8.0 s she wrenches her arm back toward the white car; hit on the place at 8.0 s: her shoulder thuds against the door of the white car and the car rocks on its springs; chest, three-quarter |
| 5 | 9–11 | (no code) | the long struggle, second shot: at 10.0 s he leans back, his weight on his heels, his boots skidding on the concrete; chest, three-quarter |
| 6 | 11–14 | WC-H2 | the peak: at 12.2 s she steps in with his pull and her free palm heel drives up under his chin, fingers up; his hand opens, her wrist free, his head snapping back; `contacts` 1, `full`, close, three-quarter |
| 7 | 14–16 | (hit on the place) | the crash in a shot of its own: at 15.0 s @tomas staggers two steps back and his back thuds into the side of the grey van, its wing mirror shaking; full |
| 8 | 16–18 | (listen) | the face after the crash: @tomas leans back against the grey van, one hand on his chin, his chest heaving; at 16.4 s his eyes find @mei's face and hold there; close on @tomas, three-quarter |

Distance: spots 0.9 m apart (punching and trapping range). Sizes: chest 4, close 3, full 1 (3 of 8 close).

### Form B

```
FIGHT — @tomas against @mei between two parked cars in the garage; she breaks free. One attacker at a time.
CAMERA — handheld and live in every shot, inside the fight, close on each contact; each cut comes after an impact, on the stumble.
DISTANCE — @mei on the car side and @tomas on the van side, an arm's length apart, face to face.
PHYSICS — every blow lands with weight at its second; the struck body gives way with the force, head first, then the shoulders, then the hips. Grip: the hand that closes on the wrist takes its whole weight at once; each pull snaps the held arm straight, the one who pulls leans back with the whole body, the one who holds plants both feet; the grip holds until the hand opens.

0–2 s · chest, three-quarter on @tomas from the side of his swing · @tomas → @mei: he wants it over in one punch. At 1.0 s he swings his right fist around from the shoulder at her head, his rear foot pivoting; her left palm meets his forearm and pushes it past her ear; his weight carries forward onto his front foot.
2–5 s · close, three-quarter on @tomas's face · @mei → @tomas: at 3.0 s his rear straight punch drives at her face and her rear palm presses his punching forearm down across his body; then her lead fist goes straight through the opened line into his chin, knuckles vertical: his head snaps back, his pinned arm still low across his belly.
5–7 s · chest, three-quarter on @tomas · @tomas → @mei: his eyes fix on her face. At 6.0 s his right hand clamps around her lead wrist.
7–9 s · chest, three-quarter on @tomas · at 8.0 s she wrenches her arm back toward the white car and her shoulder thuds against its door; the car rocks on its springs.
9–11 s · chest, three-quarter on @tomas · at 10.0 s he leans back, his weight on his heels, his boots skidding on the concrete, the grip still on her wrist.
11–14 s · close, three-quarter on @mei · @mei → @tomas: her eyes drop to his chin. At 12.2 s she steps in with his pull and the heel of her free palm drives up under his chin, fingers up, her whole arm straight behind it: his head snaps back, his hand opens, her wrist slides free.
14–16 s · full, low on the van side · at 15.0 s @tomas staggers two steps back and his back thuds into the side of the grey van, and its wing mirror shakes.
16–18 s · close, three-quarter on @tomas · @tomas leans back against the side of the grey van, one hand on his chin, his chest heaving; at 16.4 s his eyes find @mei's face and hold there, his jaw set.
```

## Example 3 · Stone courtyard, staff against a stage sword (`examples/courtyard_staff.json`)

EXT. STONE COURTYARD, NIGHT. 18 s, 21:9, 8 shots, 7 cuts. Ana (about 36, a waxwood staff) disarms Kofi (about 42, a blunt stage sword).

### The design

| Shot | Seconds | Chain | Card |
|---|---|---|---|
| 1 | 0–2 | BL-W1 | the first attack: about two steps apart, the staff across her body; at 1.0 s @kofi steps in and cuts down at her shoulder; the sword lands on the staff (blade meets wood), presses it down to her chest, her back foot sliding back half a step; `contacts` 1, `firm`, medium (the overhead arc in frame), over @ana's shoulder onto @kofi |
| 2 | 2–5 | BL-W1 → GN-T3 → ST-W6 | at 3.0 s his downward swing lands on the staff held level above her brow (blade meets wood); at 3.7 s the butt end goes into his ribs; he bends over the ribs, one step back, the sword still in hand; `contacts` 1 (his swing is his clause, not a blow of hers), `firm`, chest, over @kofi's shoulder onto @ana |
| 3 | 5–7 | (hit on the place) | at 5.2–6.0 s @kofi stumbles back two steps, bent over the ribs, and at 6.0 s he lands against the stone water trough and the water slops over its rim; full |
| 4 | 7–9 | GN-W2 | at 7.0–7.9 s she takes two quick steps in after him; at 8.0 s the staff's front end flicks up under his sword hand and the sword spins out of his fingers and drops flat onto the stones (prop row at 8.0 s); `power` `tap`, so the reaction stays in the hand; close, three-quarter, on @kofi's face (`force.on`) |
| 5 | 9–11 | GN-W4 | at 10.0 s the staff sweeps low across his lead ankle and his lead foot lifts off the stones, his weight tipping back; `contacts` 1, `firm`, full, three-quarter |
| 6 | 11–14 | ST-W5 | the peak: at 12.0 s she pushes the end of the staff into his chest and he tips over backward, one hand reaching for the stones; `contacts` 1, `firm` (a weapon caps at firm), close, three-quarter |
| 7 | 14–16 | (hit on the place) | the fall in a shot of its own: at 15.0 s @kofi lands on his back on the paving stones and his shoulder thuds against the side of the stone water trough, the water in it shivering; full |
| 8 | 16–18 | (listen) | the face after the fall: @kofi on his back by the trough, his chest heaving, the end of @ana's staff resting on his chest; at 16.4 s his eyes climb the staff to @ana's face; close on @kofi, three-quarter |

Stage combat: the blade meets the staff and falls to the stones; it never reaches a body. The fight travels: @kofi is driven back to the stone water trough (5.2–6.0 s) and @ana follows him in (7.0–7.9 s). Sizes: medium 1, chest 1, close 3, full 3 (3 of 8 close).

### Form B

```
FIGHT — @kofi with a blunt stage sword against @ana with a waxwood staff in the stone courtyard; she disarms him and puts him on his back. One attacker at a time.
CAMERA — handheld and live in every shot, inside the fight, close on each contact; each cut comes after an impact, on the stumble.
DISTANCE — @ana on the wall side and @kofi on the trough side, about two steps apart: the staff across her body in both hands, one end low toward his knees; the sword held out at chest height in his right hand.
PHYSICS — every blow lands with weight at its second; the blade meets the staff with a hard knock of wood on steel; the struck body gives way with the force, head first, then the shoulders, then the hips; every fall ends on the ground and stays there; the sword, once on the stones, lies flat where it fell.

0–2 s · medium, over @ana's shoulder onto @kofi · @kofi → @ana: he wants her off the gate. At 1.0 s he steps in and cuts down from above his head at her shoulder, onto the staff across her body: the blade lands on the wood, the staff is pressed down to her chest, her back foot slides back half a step.
2–5 s · chest, over @kofi's shoulder onto @ana · @ana → @kofi: at 3.0 s he swings the sword down at her head and the blade lands on the staff she holds level above her brow; then she steps through and drives the butt end of the staff into his ribs with both arms: he bends over the ribs and takes one step back, the sword still in his hand.
5–7 s · full, on @kofi · at 6.0 s @kofi stumbles back two steps, bent over the ribs, and lands against the stone water trough; the water slops over its rim.
7–9 s · close, three-quarter on @kofi's face · @ana → @kofi: she takes two quick steps in after him, the staff held low, her eyes on his sword hand. At 8.0 s she flicks the front end of the staff up under his sword hand with a snap of both wrists, and the sword spins out of his fingers and drops flat onto the paving stones; his right hand stays open and empty.
9–11 s · full, three-quarter on @ana · @ana → @kofi: at 10.0 s she sweeps the staff low across his lead ankle: his lead foot lifts off the stones, his weight tipping back.
11–14 s · close, three-quarter on @ana · @ana → @kofi: at 12.0 s she pushes the end of the staff straight into his chest from her back foot: he tips over backward, one hand reaching for the stones.
14–16 s · full, low by the trough · at 15.0 s @kofi lands on his back on the paving stones and his shoulder thuds against the side of the stone water trough, and the water in it shivers.
16–18 s · close, three-quarter on @kofi · @kofi lies on his back by the stone water trough, his chest heaving, the end of @ana's staff resting on his chest; at 16.4 s his eyes climb the staff to @ana's face.
```
