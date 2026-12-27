# Drawable vocabulary

Every entry is an event the model can draw: who, which body part, what it does, at which second. "Reads at" is the widest frame that still shows it: a face event never plays wider than chest-up (the builder checks it, A-FRAME). A held change uses ONE channel: at chest-up the eyes or the breath; the mouth, the lips or the jaw only in a close-up, one change at a time (at chest-up they render as lip-sucking grimaces or snarls). Write each as a state that holds to the end of its shot ("…and stays there"), with its cause in parentheses after it. Across the scene the gaze rests on the partner: a look away is an event that comes back, or holds only to the end of its shot. Named events only: no frequency quota and no list of filler moves in the prompt.

## Eyes

| Write | Reads at | Use |
|---|---|---|
| "at 7 s her eyes drop to the ring and come back to him" | chest-up | a thought about a thing; a hidden tell |
| "at 15 s her eyes go to the folded letter on the sill and come back to him" | chest-up | the hidden fact, shown once |
| "at 18 s his eyes flick to her and back" | chest-up | a secret shared with someone else in the room |
| "at 25 s her eyes reach his a moment before her head turns" | close | a reaction; the turn |
| "his eyes go to the door, the stairs, the door again" | chest-up | fear, looking for a way out |
| "at 18.8 s his eyes leave hers and drop to the counter, and stay there" | chest-up | shame; losing a contest of looks |
| "at 21 s she looks out of the window and stays there" | chest-up, three-quarter | withdrawal; the end of a conversation |
| "her eyes steady on him, to the last frame" | close | a whole-shot state with one target; write no other eye move or breath in that shot |
| "at 9 s her eyes close once, slowly, and open on him (she decides)" | chest-up | a decision: the one named blink of the scene; the word "blink" once at most |
| "at 9 s his eyes go to @teo at the back door" | any | a target outside the shot: the person or the thing and where it is in the place; never the frame's edge or a side (the scene engine writes the frame; NOTE A-EDGE) |

At chest-up the eyes go down or to the side; an upward look shows the whites and plays only in a close-up.

## Brows, lids, mouth, jaw, throat

| Write | Reads at | Use |
|---|---|---|
| "the brows draw together and down" | chest-up | anger, effort, concentration |
| "the inner brows lift a little and draw together, and stay" | close | grief, pleading |
| "the brows draw together a little, and stay" | chest-up | a surprise taken in: the stop, never a jump of the brows |
| "her lower lids tighten, and stay" | close | suspicion, a decision |
| "her eyes stop on his, and stay there" | chest-up | resolve |
| "the lips press into a line" | close, alone | holding something back |
| "only his jaw moves, once" | close, alone | a feeling clamped down |
| "the chin puckers once and steadies" | close, alone | tears held back, or their start |
| "he swallows" | chest-up, the throat in frame | fear, a word that lands |
| "the outer corners of her eyes crease, the lips still held" | close | warmth that leaks; step 2 of the laugh ladder (no smile words: they render as grins) |
| "at 6 s the news lands and the head gives back a centimetre" | chest-up | the one moving channel of a stop on news |

## The held face on serious and warm lines

On bad news, a confession, an order or a kind word the model drifts to a smile. Give the speaker a held face beside the line:
- "his eyes steady on her, his mouth closed after the last word";
- "her eyes steady on him, her mouth closed" (the straight face in comedy, held to the cut after the punch).
Gentle bad news: the giver's face held and serious, the care carried by an act on a thing ("the ball held to his chest").
After a laugh, say what the mouth does next: "…, then the mouth closes and the eyes stay on him".

## Line delivery: speech act + one live colour + the cause or the business + one vocal shape

| Speech act | Colour | Cause or business |
|---|---|---|
| admits, confesses | wearily, nervously | "to her back", "the towel twisting in his hands" |
| asks | sharply, briskly, urgently | "wet hands on the sink", "reading it off the page" |
| invites, offers | warmly, briskly | "while he pours", "holding out the cup" |
| tells, orders | warmly, briskly, urgently | "two fingers on his collar", "the plate held out" |
| answers, covers | briskly, wearily | "half rising from the chair", "her hands still in the soil" |
| teases | briskly, sharply | "untying his bow tie" |
| warns | sharply, warmly | "his hand on the door" |

One colour and one shape per line, at most 14 words in all, before the line. Shapes, where the pitch, stress, breath or tempo moves: the last word dropping, rising on the last word, the voice cracking on one named word, leaning hard on the first word or a name, the breath catching before it, a fraction too fast, trailing off at the end, wavering on one word, the last word cut off (最后一个词往下落, 最后一个词往上扬, 在某个词上嗓音一裂, 重音压在第一个词上, 话出口前呼吸一卡, 快了半拍, 尾音拖长, 在某个词上声音发虚, 最后一个词断在半截). Without a shape about half the lines come out on one pitch. Brightly, cheerfully and teasingly draw smiles; lightly, gently and plainly come out flat (on 390 takes of lines they gave 43–46 % level readings, against 17–21 % for warmly); warmly needs a held face beside it. A name in the line ("Every cent, Nadia.") gives the voice a target.

The delivery prints once, in the shot, right before the line; the LINES block on top holds the words only (a named pitch movement plus a separate delivery block lost 4:6).

### The drawing of the voice across the scene

Write the shapes as a drawing, not one note: with one pitch per line, 8 of 16 lines stayed inside 5 semitones; with a moving pitch, 1 of 16.
- The pitch moves from line to line: never the same shape twice in a row for one speaker.
- **One** line in the scene, the one that costs the most, cracks on one named word: "the voice cracking on 'home'". More than one crack reads as melodrama.
- A speaker's last line drops at its last word, trails off, or is cut off.
- Voice markers, written as one shape each:

| Marker | Write | Use |
|---|---|---|
| a crack | "the voice cracking on 'spring'" | held-back tears, tenderness; once a scene |
| a tremor | "the voice shaking on 'stay'" | fear, cold, a hold that slips |
| the fall | "the last word dropping", "the last words falling into a rasp" | tiredness, the end of a fight |
| a catch | "the breath catching before it" | a lump in the throat; the first word comes out narrow |
| the push | "leaning hard on 'every'" | an order, a claim |
| the rush | "a fraction too fast" | a lie, a cover |
| the fade | "trailing off at the end" | a thought that stops |
| the cut | "the last word cut off" | an interruption, a decision |
| the one word | "dropping on 'mine'" | the one word the speaker means |

### Pauses as events

A pause is an event with a second, a target for the eyes and a result; "a beat" written as a pause is a method word and never reaches the prompt.
- **Decision**, before a hard line: "half a second before the line, his eyes drop to the cup and come back to her".
- **Search**, inside a line: the script's own dash ("It was— Tuesday."); the eyes go to the side while it holds.
- **Weighing**, after the partner's line: the face answers before the mouth: "at 12.5 s her eyes stop on his; at 13.2 s she answers".
- **Refusal**, a word that will not come: "her lips part and close; the second try makes it out".

## Breath and mouth sounds (also listed in the sound line with their seconds)

- "a sharp breath in"; "the breath catches high in the chest".
- "a long breath out through the nose, and the shoulders settle".
- "one short laugh of breath through the nose, then the mouth closes, the eyes on him" (kept out of a delivery before a line, where it turns into a grin).
- "one stifled sob at 18.8 s" (in the sound line only, outside the peak; in the acting text, the breath catching and the chin; 2.1: in the peak beat a sob may stand in the acts too); "a sniff at 20 s"; "a dry throat-clear".
- "the chest rises and falls" (for breathing seen; vapour only in the cold).

## Head, body, distance

- "the head tips a few degrees toward him (listening)"; "the head moves a little with the breath"; "the chin lifts"; "the head drops"; "the shoulders jump once"; "the shoulders drop with one long breath out".
- "a half step in, so close he has to tip his head back"; "a step back to the door"; "stands between him and the door".
- "perched on the front edge of the chair, the knees turned toward the door"; "leans back, the arms along the chair back".
- "her back to him" (a back kept on purpose; body tells only).
- "holds still, the whole body pressed against the question" (restraint as an act).

## Big moments, with a second and a size

- **Tears** (only when the scene asks for them, in the peak beat only (2.1, the open peak), in a close-up, the face held 6–10 s three-quarter), one change at a time: "at 15.6 s the chin puckers once and steadies; at 16.4 s the lower lids fill, and stay; at 17 s one tear spills over the near lower lid and runs down the cheek to the jaw"; the sob in the sound line.
- **A held-back tear:** "at 18 s she presses the back of her wrist under one eye, once, and looks back at him".
- **Shout:** "shouting at full volume, the mouth open about 4 cm, the neck tendons standing, the chest pushed forward".
- **Scream:** "the mouth opens wide on the scream, the lips pulled back, the neck cords standing out" (a close-up, one shot).
- **Laugh**, only when the brief has one: the ladder in SKILL.md §8, in a close-up, steps about 0.8 s apart, each step once and never back, away from the same person's lines. The hand or a prop at the mouth comes 1 s after the face has read, or never (A-HIDE). The listener catches it a second later.
- **Fear:** "the body stops; the eyes go to the door, the stairs, the door again; a sharp breath in"; "the hand goes to the throat".
- **Effort:** "brows knotted down, eyes narrowed, hard breath through the nose", worded differently in each shot; the open mouth only at the peak; the effort ends on the next act.
- **Grab, struggle, release** (spec type `confront`): "at 9 s her right hand clamps around his left wrist; at 10.2 s he wrenches toward the aisle; at 11.4 s she leans back, her weight on her heels, and a crate of apples tips off the stall; at 14 s her hand opens and his wrist slides free". The release in a medium that frames both hands.
- **A worn item taken off:** "at 19 s she pulls the cloth cap off her head and holds it in both hands"; the act with its second ends the costume lock. A state row for it reads "worn on her head", with no holder named.
- **The peak as a prop act:** "at 22 s the fist closes on the rail"; "at 17.5 s two fingers straighten his collar".

## Moments that need a form

- **A word lost mid-sentence:** the line stops on a dash, the business stops with it ("the cup stops in the air at his chest, his mouth open on the next word"), the hand searches the air for the name; the partner covers in her own next line.
- **The ask that is never spoken:** an open palm held out while the talk is about something else; the other person gives the thing back without a word.
- **A dance:** the shared sway is the running business; the act is the sway stopping and starting again, a hand moving on the partner's shoulder.
- **Pretending to carry on:** the business continues through the blow (he cuts, forks a bite and chews, his eyes on the plate), and the weight shows in one held change of the brows or the mouth.

## Secondary action by source

| Source | Running business | The change on the key beat |
|---|---|---|
| cup, glass | turned a quarter turn; held in both hands; refilled for the partner | stops halfway to the mouth and is set down; pushed across to the partner |
| plate, dough, task | dried round and round; kneaded | dried a third time; set down with both hands flat beside it; the plate sinks under the water |
| ring | turned with the thumb | slid off and closed in the fist |
| cuff, sleeve | tugged down over the wrist | buttoned, done |
| collar, tie | loosened with one finger | the partner's collar straightened with two fingers |
| coat | the top button done up | the empty pocket patted, twice |
| cigarette | turned unlit in the fingers | crushed out half-smoked |
| keys | turned in the fist | set down on the table between them |
| glasses | cleaned on the shirt | taken off and folded |
| pen, page | the page turned, a finger run down it | the page laid flat on the desk |
| phone | held face down | turned face down on the table |
| paper, letter | folded smaller | held up in front of the mouth |
| hair | a strand tucked behind the ear | the hand stops halfway |
| the partner | — | two fingers on the collar; fingers slide between his and close; a hand cupping the cheek |
| the place | a chair lifted onto a table | the chair set back down on its legs |

One business per person per shot, in a hand the frame holds, from more than one source across the scene. It carries the subtext (eating through the break-up, buttoning his coat instead of asking him to stay) and changes on the key beat; decorative business adds nothing. A gesture held frozen for more than ~3 s reads as a pose: change it or finish it. Hair and cloth move only with a driver: a wind with its carrier, a turn, a run.

## Listener channels (one per listener per line, varied shot to shot, only where the shot sees the listener's face or profile)

- eyes: "at 12.8 s his eyes drop to the sunken seat and come back up to her face";
- touch: "at 20 s his hands close around the full glass";
- the business stopping: "at 9.4 s her hands stop in the suds and the plate sinks under the water";
- breath with the shoulders: "at 18.4 s her shoulders drop with one long breath out";
- weight: "at 9.2 s he sets the chair down and shifts his weight toward the door";
- chin, head: "at 8.4 s she lifts her chin and straightens her back".

## What renders badly, with the replacement

| Written | Renders as | Write |
|---|---|---|
| smile, grin, laugh, smirk; "amused", "teasing", "charming", "too bright" | broad grins, mugging | the act and a held face; no smile words (2.0); a laugh only as the ladder, when the brief has one |
| "starts a grin and cancels it"; a mouth corner 2–3 mm for contempt | a full grin; a warm smile | one held change with its cause; the eyes stop on the partner |
| named micro-flashes, several measured cues on one face, 1–2 mm at chest-up | grimaces, or nothing | one held change at the turn, close-up |
| "lower teeth showing", "lips peeled back"; effort then "the lips soften" | a grin during the crisis | brows down, lips pressed; end on the next act |
| wet, glassy, moist, shining eyes; "tears she does not let fall" | tears | no wet words at the eyes outside the peak beat: the held tear as an act; at the peak (2.1, the open peak) the tear with its path, wet eyes and a sob pass |
| catchlights, a glint, a flame or light in the eyes; "eyes blazing"; "the whites showing" | glowing eyes, white discs | the light on a thing of the place |
| "visible breath" | vapour | "the chest rises and falls" |
| a feeling label ("sad", "guilty", "scared", "tense", "menacing"); "walks to the door, tense" | a generic face; A-to-B movement | the task, the act, the cause |
| the generic peak line on top of tears, a breaking voice, red rims | shouting, bared teeth | one act at its second |
| "fury" over a line marked low | a gaping shout | the act that carries the fury, the delivery as a speech act |
| a hidden feeling with no tell | nothing | one timed tell that holds |
| a look or face event on a back | the person turned to the lens | a shot that sees the face, or a body tell |
| a line on a back, in a wide, from overhead, read head-down | a lost line | medium or closer, face front or three-quarter |
| quoted first-person thought; "lips still"; "murmurs to himself" | spoken, mumbled | the cause in parentheses, third person |
| speakable words in task text ("make him take it back") | a new line | an act and a third-person cause |
| "as if to drink" | he drinks | the act that happens |
| crying with no sound; silence words at a peak | silent weeping; a music score | timed sobs and breaths over a running sound bed |
| a stare "at a point above the lens" | downcast eyes | one target in the scene, the eyes steady on it |
| a delivery that names only an act ("tells him while she turns the glass") | a monotone, whispered line | the act plus one live colour and a shape: "tells him warmly while she turns the glass, the last word dropping" |
| "mouth sets", "jaw set", "lids tighten and mouth sets" at chest-up | lip-sucking grimaces, snarls | one channel: the eyes or the breath |
| "a short laugh of breath first" in a delivery; a punch line with no held face after it | a broad grin | the line with a colour; after it, "the mouth closed, the eyes on him" |
| a peak with the hands or a prop (the bottle set down, the wrap pulled off) in a face shot | the act out of frame | 2.1: the peak stays close: the hand brought up into the face's frame ("the phone rising into the frame"), or the hand act in the beat before and the face's answer in the peak's close-up |
| a prop changed by an act with no state row, or in a frame too tight for it | the prop unchanged, the act unseen | a frame that holds the prop and a state at the act's second |
| a worn row naming the wearer ("on @ingrid's hands") | the item printed as held | "worn on her hands" |
| brightly, cheerfully, teasingly; a pair such as "politeness over amusement" beside an offer | a smile or a grin | another colour; a top layer that is not amusement, delight or fondness |
| gentle bad news with "gently" or "kindly" and no face written | the giver smiles | a held, serious face and the care as an act on a thing ("the ball held to his chest") |
| an upward look at chest-up (to a mirror, to someone standing) | the whites of the eyes | eyes down or to the side; the upward look only in a close-up |
| a listening act on a listener seen from behind | nothing reads | a set-up that sees the face or profile, or the reaction in its own shot |
| an open waiting palm toward the partner | an accusation | an act on a thing |
| a face change plus a hand at the face on one peak | one of the two lost | the hand act in a medium, then the face in a close-up |
| "low", "even", "dry" in a bible voice | flat readings in every line | the language, the accent with its markers, the age |
| a grab written as a strike type | punches | `confront`, the grip and the pulls verbatim |
| a warm or bad-news line with no face written | a smile on the speaker | the held face beside the line |
| a mock gasp, a held grin in comedy | mugging | the situation and the business, played straight |
| a turn in a wide, a profile two-shot, a silhouette, an insert, a steep angle | the acting disappears | chest-up or close, the face three-quarter or front |
| open palms or a reaching hand held for 5–7 s | a frozen pose | the gesture changes or finishes within ~3 s |
| one effort phrase repeated in every shot | a one-note snarl | a new channel each shot |
| an unasked habit or tic | comedy | nothing |
| a prop named as a gaze target in a close-up without its holder | a floating prop | the edge and the holder's hand |
| camera or crew nouns in acting text | a drawn device | what the frame shows |
| the word "blink" in every shot; "zero blinks" per shot | a blinking tic | one named blink in the scene; "the eyes stay on him" |
| the eyes parked down for the whole scene | a bowed statue | the gaze on the partner; a look down as an event that comes back |
| a quarter-second flash of the whole feeling | nothing, or a grimace | one tell at its second that holds |
| a face event in a wide or a medium | nothing reads | chest-up or closer; or the act with the hands |
| an event within 1 s of a cut | dropped | earlier, or in the next shot |
| "low", "quiet", "slow", "dry", "flat", "even" in a voice or a delivery | a monotone | one live colour and one shape; restraint as a held movement ("the voice cracking on 'home'") |
| the timbre in many words ("a deep bass, sixty, hoarse") | the model's own voice | the language, the accent with its markers, the age; an audio reference for an exact timbre |
| capitals for the stressed word; "…" in a line you write | a shout; a mumble | "leaning hard on 'sister'"; a dash for a break |
| a cut-in as a silent breath | she breathes in and sits | a real started word, one or two, ending on a dash |
