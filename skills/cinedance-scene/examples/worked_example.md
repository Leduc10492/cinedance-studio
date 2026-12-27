# Worked example: request → treatment → spec → prompt

> CineDance 1.2.1: this example writes its acting by hand in the spec, as Higgsfield's engine did. In CineDance that build now stops with ERROR A-HAND: the acting goes into `<id>.acting.json` and through cinedance-acting's builder (SKILL.md § Acting tasks). It is kept to show how the engine prints each field; its build runs with `SCENE_ACTING=hand`.

The spec is `examples/worked_kitchen.json`; build it with `python3 -I scripts/g40.py build examples/worked_kitchen.json` (Chinese) or `--lang en` (English, shown below). Every word of the prompt below is the script's output.

## 1. The request

> INT. SMALL FLAT KITCHEN - 2 AM. One lamp over the table. Abel, in his sixties, washes a cup that is already clean. His daughter Marta, about thirty, comes in holding a debt collector's letter she found in his coat. She puts it on the table. He keeps washing. She: How long? He: Since spring. He turns off the tap.

Two people, one prop, two lines, an ending gesture. Everything in it is story: the clean cup, the letter found in his coat, "He keeps washing", the tap. The prompt must keep each of these as written.

## 2. The treatment (written first, in the spec as `treatment`)

```json
{
 "intent": "Two in the morning in a small flat kitchen. @abel, in his sixties, keeps rinsing a cup that has been clean for a long time. His daughter @marta comes in with a debt collector's letter she found in his coat, lays it flat on the table and closes in behind his back, waiting for him to tell her himself. He gives her two words, sets the cup down and turns off the tap.",
 "stakes": "@marta needs the truth from his own mouth; @abel wants one more ordinary night before his shame is spoken.",
 "subtext": "her calm holds down her fear for him, his washing holds down his shame; the running water is the only thing still talking",
 "peak": "at 13 s he sets the cup in the sink and turns off the tap, and the sudden quiet is his confession",
 "mood": "hushed and close, a family secret at night",
 "look": "35 mm colour negative, fine grain, the one warm pool on the yellow oilcloth and the rest of the room sinking into brown dark that keeps its texture",
 "key_image": "@abel's two hands resting on the edge of the sink, the clean cup lying in it, @marta one step behind him",
 "blocking": "She closes the distance in three moves (doorway, table, his back) and gives back one step after his answer; he never leaves the sink.",
 "camera": "Her side from the doorway past a chair back; his face only at the end, low from the draining rack.",
 "wants": {
  "@marta": "to make him say it himself",
  "@abel": "to keep the night ordinary"
 }
}
```

- **Intent** keeps the user's actions and props in the user's order, with the @tags.
- **Stakes** and **subtext** are what each one wants and hides; they become `want`, `hides`, `plays` and each beat's `wants`.
- **Blocking**: she closes the distance in three moves and gives one back; he never leaves the sink. That is `blocking.moves`: doorway → table (1.2–2.8 s), table → its corner (4.6–5.8 s), corner → behind him (8–9 s), back to the corner (13.6–14.6 s).
- **Camera**: her side first, his face only at the end, from low: the `force` of beats 2–4 (beat 4 `setup: "E"`).
- **Peak**: the tap at 13 s becomes beat 4's `peak: true`, `key: 13`, its `turn` and its `sfx` ("the running water stops at 13s").
- The lines are never quoted in the treatment; they live in `say` only.

## 3. The spec, filled from the treatment

Four beats (3 + 3 + 4 + 5 s). The last one, word for word from `examples/worked_kitchen.json`:

```json
{
 "t": 5,
 "type": "talk",
 "who": "@abel",
 "to": "@marta",
 "peak": true,
 "key": 13,
 "do": {
  "en": "@abel stands at the sink, turned toward the draining rack, @marta a step behind him; at 13.6s she steps back to the table",
  "zh": "@abel 站在水槽前，身子朝着沥水架， @marta 在他身后一步远；13.6秒时她退回到小桌边"
 },
 "say": {
  "who": "@abel",
  "line": "Since spring.",
  "how": {
   "en": "admits it wearily to the cup in his hands",
   "zh": "对着手里的杯子疲惫地承认"
  }
 },
 "by": {
  "en": "at 11s his hands hold the cup still under the running water",
  "zh": "11秒时他的双手把杯子停在流水下"
 },
 "why": {
  "en": "the cup has been clean for a long time",
  "zh": "杯子早就洗干净了"
 },
 "turn": {
  "t": 13,
  "cause": {
   "en": "tiredness wins over shame; the cup is clean",
   "zh": "疲惫压过了羞耻；杯子已经干净了"
  },
  "by": {
   "en": "he sets the cup down in the sink and turns off the tap; both hands come to rest on the edge of the sink",
   "zh": "他把杯子放进水槽，关上水龙头；双手落在水槽边上"
  }
 },
 "face": {
  "en": "his eyes on the cup in the sink, his mouth closed after the last word",
  "zh": "他的目光落在水槽里的杯子上，说完最后一个词后嘴合上"
 },
 "sfx": {
  "en": "the running water stops at 13s; the hum of the fridge stays",
  "zh": "13秒时流水声停了；冰箱的嗡嗡声还在"
 },
 "force": {
  "size": "medium",
  "angle": "three_quarter",
  "setup": "E"
 }
}
```

`do` is the action as it is seen, with its seconds; `by` is one act aimed at her with its `why`; the `turn` carries the peak; `face` holds the look after the last word; `how` is a speech act + one live colour.

## 4. The build

`python3 -I scripts/g40.py build examples/worked_kitchen.json --lang en` writes `out/worked_kitchen_en.prompt.txt` (about 1416 est. tokens, inside the reading window). The report keeps four CHECKs of the planner (B-REPEAT, B-NOSETUP, B-SEES, B-SIDE): they come from the frames this spec forces on beats 2–4 and say what to change if the takes show a back of a head; the forced frames stay. The prompt below is the 2.3.2 text: 2.4.0 writes it with `camera_style: "plan"`, `frame_words: "full"` and `shot_layout: "plan"` in the spec. By default 2.4.0 prints no third or side words and lays the shots out by its live rules, so its shots differ. The prompt:

```text
Two in the morning in a small flat kitchen. @abel, in his sixties, keeps rinsing a cup that has been clean for a long time. His daughter @marta comes in with a debt collector's letter she found in his coat, lays it flat on the table and closes in behind his back, waiting for him to tell her himself. He gives her two words, sets the cup down and turns off the tap. @marta needs the truth from his own mouth; @abel wants one more ordinary night before his shame is spoken. Under the words: her calm holds down her fear for him, his washing holds down his shame; the running water is the only thing still talking. The peak: at 13 s he sets the cup in the sink and turns off the tap, and the sudden quiet is his confession. The mood: hushed and close, a family secret at night. The look: 35 mm colour negative, fine grain, the one warm pool on the yellow oilcloth and the rest of the room sinking into brown dark that keeps its texture. The light is the light of @kitchen: the bare bulb in the white enamel shade over the table, warm amber. The colours: faded yellow, pale green, cream, brown-black. The image to remember: @abel's two hands resting on the edge of the sink, the clean cup lying in it, @marta one step behind him.

Pictures:
@abel: Abel, a lean grey-haired man of about sixty-four, gold reading glasses pushed up on his forehead, a dark brown cardigan over a blue-grey checked shirt, dark brown eyes; voice: a slightly hoarse sixty-four-year-old man's voice with a light Portuguese accent.
@marta: Marta, a tall slim woman of about thirty, dark hair in a low ponytail, a long mustard cardigan over a black T-shirt, dark brown eyes; voice: a clear thirty-year-old woman's voice with a light Portuguese accent.
@kitchen: the small kitchen of the flat — the space, its things and its light as in this picture; the clean white cup as drawn here.
the folded letter: one sheet of white paper folded in three, a printed red band across its top edge, about the size of a hand.

Lines, word for word; each is said once, by its speaker, and the mouth closes after the last word:
7 s · @marta: {How long?}
11 s · @abel: {Since spring.}

Shots:
Shot 1 (0–3 s). From beside the doorway, past the table toward the sink, a medium shot from above, looking down on @abel, his face on the right third, @marta soft on the left; the view slides past the back of a wooden chair and in to the chest up. @abel stands at the white sink, turned toward the draining rack, rinsing the clean white cup under the running tap and turning it in his big hands; at 1.2s @marta comes in through the doorway from the dark hallway, the folded letter in her right hand, and crosses straight to the table. At 2 s his hands slow on the cup, still turning it under the water — he hears her steps behind him.
Shot 2 (3–6 s): cut to a medium shot on @marta in three-quarter, seen from beside the doorway, past the table toward the sink, her face on the left third, the back of a wooden chair filling the other side, @abel sharp on the right; the view arcs in to the chest up. @marta stands at the table on the doorway side, her eyes on his back. At 4.2 s @marta sets the folded letter flat on the yellow oilcloth and slides it toward the sink side of the table — she wants it to be the first thing he sees when he turns. After the letter is down, at 4.6s she comes round the table toward him. At 5 s his hands stop on the cup for a breath, then go on rinsing it.
Shot 3 (6–10 s). The view eases in to head and shoulders, the handheld breath quicker: a medium close-up on @marta in three-quarter, from beside the doorway, past the table toward the sink, her face on the right third, the back of a wooden chair filling the other side, @abel soft on the left. @abel keeps rinsing the cup at the sink, his back to @marta; @marta stands at the corner of the table, two fingertips on the letter. At 7 s her eyes go from the letter to the back of his head, and stay — she wants him to answer it himself. At 7 s @marta asks his back plainly, her fingertips on the letter: {How long?} At 8s she leaves the letter and steps in behind him. At 8.9 s she swallows once, her eyes still on him.
Shot 4 (10–15 s): cut to a medium shot on @abel in three-quarter, seen from over the worktop beside the draining rack, toward the sink, from low, looking up, his face on the right third, @marta soft on the other side; the view slides past the draining rack with two plates and in to the chest up, the handheld breath quicker. @abel stands at the sink, turned toward the draining rack, @marta a step behind him. At 11 s his hands hold the cup still under the running water — the cup has been clean for a long time; his eyes on the cup in the sink, his mouth closed after the last word. At 11 s @abel admits it wearily to the cup in his hands: {Since spring.} At 13 s he sets the cup down in the sink and turns off the tap; both hands come to rest on the edge of the sink. That is the turn: tiredness wins over shame; the cup is clean. At 13.6s she steps back to the table. Sound: the running water stops at 13s; the hum of the fridge stays. This is the heaviest moment of the scene. The last frame: @abel stands at the sink, both hands resting on its edge, the clean cup in the sink.

16:9, 15 s, 4 shots, hard cuts at 3, 6, 10 s; real-time pace; handheld on the shoulder, the frame breathing with the actors to the last frame. Sound: only the live sound of the place — the tap running into the enamel sink, the low hum of the old fridge — with the lines and the sounds of the action. Every face, costume and prop stays the same from first frame to last, and the light is always the light of @kitchen. The lines live only in the sound; the picture stays a clean film frame.
```

What to see in it:
- **Part 1** is the treatment (intent, stakes, subtext, peak, mood, look) with the card's light and the key image; **part 2** one line per picture; **part 3** the two lines with their seconds; **part 4** one paragraph per shot; **part 5** one closing line.
- Every `do` is there as written ("rinsing the clean white cup", "the folded letter in her right hand", "two fingertips on the letter"), every line twice (the lines part and its shot), the ending image as the last frame: no F-INTENT.
- The shot sentences change form (from a place; "cut to"; the move first). Each names the size, whose face, which third, what holds the other side and one move (the third and the side: `frame_words: "full"` only).
