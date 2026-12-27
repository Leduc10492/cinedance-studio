# Example 1 · Two-person confession

## The scene

INT. SMALL KITCHEN — NIGHT. 30 s, 16:9. Nadia (about 45) washes up at the sink under the dark window. Owen (about 47), her husband, dries behind her with a tea towel. He has lost their house savings; she found the bank letter on Monday and has said nothing.

## The design

- **Event:** the secret is out, and she keeps him.
- **Owen:** wants to hear her say they will get through it; obstacle: her back, her busy hands; tactic: to stall, then to confess, carried by his hands (the one plate dried round and round, then set down); on his bad-news lines a held face: the eyes on her, the mouth closed after the last word.
- **Nadia:** wants him to say all of it himself; hides that she already knows; tell: her eyes to the letter and back; tactic: her hands keep washing so that he says it to her back, then hold out the wet plate.
- **Business carrying the subtext:** the plate dried a third time (he stalls), set down with his hands gripping the counter and letting go (he says it); her hands stopping in the suds (it lands); the wet plate held out (she keeps him).
- **Deliveries:** "admits it wearily … the last word dropping", "asks him sharply … rising on the last word", "answers wearily … the voice cracking on her name", "tells him warmly … leaning hard on the first word": one live colour and one vocal shape each.
- **The turn:** her decision as one channel, a long breath out at 21 s with the shoulders dropping, then the plate held out at 22 s; the peak, so a close-up at three-quarter (2.1; it was a medium), the wet plate rising into the frame. His answer gets its own medium over her shoulder.
- **Prop states:** two plates, each change with a row at its second: the dry plate (in his hands, then on the counter) and the wet plate from the suds (in the sink, held out between them, in his tea towel).

## Form A · spec fields

Built by `scripts/acting_build.py` from the compact spec `examples/confession.json` (`--form a` prints this block, `--form b` the Form B below). Merge into a spec that holds the people, the place with its plan and set-ups, `cast`, `dur`, `aspect` and `blocking` (shapes as in the cinedance-scene's worked example). Drop or remap the `setup` letters to your place; add a `things` record with an en/zh `name` for each `props` key. Built with the cinedance-scene engine in its default Chinese build and with `--lang en`, it gives exit 0, every acting field in the prompt, and none of the codes in `form_a.md` (checked with 1.9.0; the blocks below rebuilt with 2.1.0 on 22.11, not re-run in the scene engine).

```json
{
 "want": {
  "@owen": {
   "en": "to hear her say they will get through it",
   "zh": "想听她说一句，这一关他们过得去"
  },
  "@nadia": {
   "en": "to make him say all of it himself",
   "zh": "想让他自己把话全说出来"
  }
 },
 "tasks": {
  "@owen": {
   "wants": {
    "en": "to hear her say they will get through it",
    "zh": "想听她说一句，这一关他们过得去"
   },
   "against": {
    "en": "her back to him and her hands busy in the suds",
    "zh": "她对着他的后背和在泡沫里忙着的双手"
   },
   "tactic": {
    "en": "his hands keep drying the one plate round and round, then set it down so that he can say it to her back",
    "zh": "他的双手一圈一圈地擦着同一个盘子，然后把它放下，好对着她的背把话说出口"
   },
   "eyes": {
    "en": "on her hands in the suds, then her back; on the counter after his last line, and back on her face when she holds out the plate",
    "zh": "看着她在泡沫里的手，再看她的背；说完最后一句，目光落到台面上；她递出盘子时，目光回到她脸上"
   },
   "inner": {
    "en": "she will ask how much, and the answer is all of it",
    "zh": "她会问有多少，而答案是全部"
   }
  },
  "@nadia": {
   "wants": {
    "en": "to make him say all of it himself",
    "zh": "想让他自己把话全说出来"
   },
   "hides": {
    "en": "that she found the bank letter on Monday",
    "zh": "她周一就发现了那封银行来信"
   },
   "against": {
    "en": "his stalling behind her with the same plate",
    "zh": "他拿着同一个盘子在她身后的一拖再拖"
   },
   "tactic": {
    "en": "her hands wash on in the suds until he has said it to her back himself; at the end they hold a wet plate out to him",
    "zh": "她的双手在泡沫里一直洗，直到他自己对着她的背把话说出来；最后，她把一个湿盘子递向他"
   },
   "eyes": {
    "en": "on the plates in the suds; on his face once she turns; on the folded letter once",
    "zh": "看着泡沫里的盘子；转过身后看着他的脸；看一次那封折着的信"
   },
   "inner": {
    "en": "the letter has lain on the windowsill since Monday",
    "zh": "那封信从周一起就放在窗台上"
   }
  }
 },
 "hides": {
  "@nadia": {
   "en": "that she found the bank letter on Monday",
   "zh": "她周一就发现了那封银行来信"
  }
 },
 "props": {
  "letter": {
   "holder": null
  },
  "dry_plate": {
   "states": [
    [
     {
      "en": "dry, turning in the tea towel",
      "zh": "擦干了，在茶巾里转着"
     },
     0,
     6.5,
     {
      "en": "in @owen's hands",
      "zh": "在 @owen 手里"
     }
    ],
    [
     {
      "en": "dry, set down",
      "zh": "擦干了，放下了"
     },
     6.5,
     30,
     {
      "en": "on the counter",
      "zh": "在台面上"
     }
    ]
   ]
  },
  "wet_plate": {
   "states": [
    [
     {
      "en": "wet, in the suds",
      "zh": "湿的，泡在泡沫里"
     },
     0,
     22,
     {
      "en": "in the sink",
      "zh": "在水槽里"
     }
    ],
    [
     {
      "en": "wet, held out to him",
      "zh": "湿的，递向他"
     },
     22,
     28,
     {
      "en": "between @nadia and @owen",
      "zh": "在 @nadia 和 @owen 之间"
     }
    ],
    [
     {
      "en": "wet, in the tea towel",
      "zh": "湿的，裹在茶巾里"
     },
     28,
     30,
     {
      "en": "in @owen's hands",
      "zh": "在 @owen 手里"
     }
    ]
   ]
  }
 },
 "beats": [
  {
   "type": "establish",
   "who": "@owen",
   "to": "@nadia",
   "t": 5,
   "thing": "dry_plate",
   "do": {
    "en": "@nadia washes plates in the suds at the sink, her back to @owen; @owen stands an arm's length behind her with a striped tea towel, drying one plate round and round",
    "zh": "@nadia 在水槽的泡沫里洗盘子，背对着 @owen ； @owen 拿着一条条纹茶巾站在她身后一臂远的地方，一圈一圈地擦着同一个盘子"
   },
   "by": {
    "en": "at 3s he turns the dry plate over and dries it again, his eyes on her hands",
    "zh": "3秒时他把擦干的盘子翻过来又擦一遍，眼睛看着她的手"
   },
   "why": {
    "en": "he is putting off the words",
    "zh": "他在拖延开口"
   },
   "force": {
    "setup": "D",
    "size": "medium",
    "angle": "three_quarter"
   }
  },
  {
   "type": "talk",
   "who": "@owen",
   "to": "@nadia",
   "t": 6,
   "thing": "dry_plate",
   "do": {
    "en": "@nadia keeps washing at the sink, her back to @owen; at 9.9s @owen's hands let go of the counter edge",
    "zh": "@nadia 背对着 @owen ，在水槽边继续洗； 9.9秒时 @owen 的双手松开台面边缘"
   },
   "against": {
    "en": "she keeps washing, the same as any night",
    "zh": "她照常洗着，和每个晚上一样"
   },
   "by": {
    "en": "at 6.5s he sets the dry plate down on the counter and grips the counter edge with both hands",
    "zh": "6.5秒时他把擦干的盘子放到台面上，双手抓住台面边缘"
   },
   "why": {
    "en": "his hands need to be empty to say it",
    "zh": "他得空出双手才说得出口"
   },
   "say": [
    {
     "who": "@owen",
     "line": "I lost the house money.",
     "how": {
      "en": "admits it wearily to her back, the last word dropping",
      "zh": "疲惫地对着她的背承认，最后一个词往下落"
     },
     "t": 7.2
    }
   ],
   "listens": {
    "who": "@nadia",
    "wants": {
     "en": "to let him finish it himself",
     "zh": "想让他自己说完"
    },
    "by": {
     "en": "at 9.4s her hands stop in the suds and the plate she holds sinks under the water",
     "zh": "9.4秒时她的手停在泡沫里，手里的盘子沉进水里"
    }
   },
   "face": {
    "en": "his eyes on her back, his mouth closed after the last word",
    "zh": "他的眼睛看着她的背，说完最后一个词嘴就合上"
   },
   "force": {
    "setup": "B",
    "size": "medium",
    "angle": "three_quarter"
   }
  },
  {
   "type": "talk",
   "who": "@nadia",
   "to": "@owen",
   "t": 5,
   "thing": "letter",
   "do": {
    "en": "@nadia stands at the sink, the tap running",
    "zh": "@nadia 站在水槽边，水龙头开着"
   },
   "by": {
    "en": "at 12s she turns off the tap and turns to face him",
    "zh": "12秒时她关上水龙头，转身面对他"
   },
   "why": {
    "en": "she needs to see his face for the answer",
    "zh": "她要看着他的脸听这个回答"
   },
   "say": [
    {
     "who": "@nadia",
     "line": "All of it?",
     "how": {
      "en": "asks him sharply, wet hands on the sink, rising on the last word",
      "zh": "尖锐地问他，湿手撑在水槽上，最后一个词往上扬"
     },
     "t": 12.8
    }
   ],
   "leak": {
    "en": "at 14.8s her eyes go to the folded letter on the windowsill and come back to him",
    "zh": "14.8秒时她的眼睛移向窗台上那封折着的信，又回到他身上"
   },
   "force": {
    "size": "chest",
    "angle": "three_quarter"
   }
  },
  {
   "type": "talk",
   "who": "@owen",
   "to": "@nadia",
   "t": 4,
   "do": {
    "en": "@owen faces her an arm's length away, the tea towel in his fists",
    "zh": "@owen 隔着一臂远面对她，茶巾紧紧握在拳头里"
   },
   "by": {
    "en": "at 18.8s his eyes leave hers and drop to the counter, and stay there",
    "zh": "18.8秒时他的目光从她眼睛上移开，落到台面上，停在那里"
   },
   "why": {
    "en": "her look is too much for him",
    "zh": "她的目光太沉，他只能躲开"
   },
   "say": [
    {
     "who": "@owen",
     "line": "Every cent, Nadia.",
     "how": {
      "en": "answers wearily, the towel twisting in his hands, the voice cracking on her name",
      "zh": "疲惫地回答，茶巾在手里拧着，在她的名字上嗓音一裂"
     },
     "t": 17
    }
   ],
   "face": {
    "en": "his mouth closed after the last word",
    "zh": "说完最后一个词嘴就合上"
   },
   "force": {
    "size": "chest",
    "angle": "ots"
   }
  },
  {
   "type": "talk",
   "who": "@nadia",
   "to": "@owen",
   "t": 6,
   "peak": true,
   "key": 22,
   "thing": "wet_plate",
   "do": {
    "en": "@nadia stands at the sink facing @owen, her hands back in the suds; after her line her mouth closes and her eyes stay on him",
    "zh": "@nadia 站在水槽边面对 @owen ，双手又放回泡沫里；说完那句话，她的嘴合上，眼睛一直看着他"
   },
   "by": {
    "en": "at 21s her shoulders drop as she breathes out once, long, and she stays facing him",
    "zh": "21秒时她长长地呼出一口气，肩膀沉下来，仍面对着他"
   },
   "why": {
    "en": "she decides to keep him",
    "zh": "她决定留下他"
   },
   "turn": {
    "t": 22,
    "cause": {
     "en": "it is the only answer she has tonight",
     "zh": "这是她今晚唯一的回答"
    },
    "by": {
     "en": "she lifts a wet plate out of the suds and holds it out to him",
     "zh": "她从泡沫里拿起一个湿盘子，递向他"
    }
   },
   "say": [
    {
     "who": "@nadia",
     "line": "Then dry this one.",
     "how": {
      "en": "tells him warmly, the plate held out, leaning hard on the first word",
      "zh": "温暖地告诉他，盘子递在手里，重音压在第一个词上"
     },
     "t": 22.6
    }
   ],
   "force": {
    "size": "close",
    "angle": "three_quarter"
   }
  },
  {
   "type": "listen",
   "who": "@owen",
   "to": "@nadia",
   "t": 4,
   "thing": "wet_plate",
   "do": {
    "en": "@owen stands facing @nadia, the tea towel open across his palms",
    "zh": "@owen 面对 @nadia 站着，茶巾摊开在两只手掌上"
   },
   "by": {
    "en": "at 27s he takes half a step in to her",
    "zh": "27秒时他朝她迈近半步"
   },
   "why": {
    "en": "he hears what she means",
    "zh": "他听懂了她的意思"
   },
   "turn": {
    "t": 28,
    "cause": {
     "en": "it is her answer",
     "zh": "这就是她的回答"
    },
    "by": {
     "en": "he takes the plate in the tea towel and dries it",
     "zh": "他用茶巾接过盘子，擦了起来"
    }
   },
   "force": {
    "size": "medium",
    "angle": "ots"
   }
  }
 ]
}
```

## Form B · paragraphs for a hand-written prompt

The head block sits near the top of the prompt; each shot's paragraph goes inside that shot, after its framing.

```
LINES — word for word, each spoken once, by its own speaker:
1 · 7.2–9.7 s · @owen to @nadia: {I lost the house money.}
2 · 12.8–14.5 s · @nadia to @owen: {All of it?}
3 · 17–18.7 s · @owen to @nadia: {Every cent, Nadia.}
4 · 22.6–24.7 s · @nadia to @owen: {Then dry this one.}
ACTING —
@owen needs to hear her say they will get through it. His hands keep drying the one plate round and round, then set it down so that he can say it to her back (she will ask how much, and the answer is all of it). @owen's eyes: on her hands in the suds, then her back; on the counter after his last line, and back on her face when she holds out the plate.
@nadia needs to make him say all of it himself. Her hands wash on in the suds until he has said it to her back himself; at the end they hold a wet plate out to him (the letter has lain on the windowsill since Monday). @nadia's eyes: on the plates in the suds; on his face once she turns; on the folded letter once. @nadia keeps one fact back: she found the bank letter on Monday; it shows once, at 14.8 s.
The peak, at 22 s: she lifts a wet plate out of the suds and holds it out to him.
Each person plays one unbroken line through the whole clip; what they feel shows only in what they do, one reaction at a time, at real human speed.
Each line is spoken once, by its own speaker; the listener's mouth stays closed.
SOUND — the tap running into the suds, plates knocking softly in the water and the fridge humming, under every shot.
PROPS — the dry plate: dry, turning in the tea towel, in @owen's hands to 6.5 s; dry, set down, on the counter from 6.5 s. The wet plate: wet, in the suds, in the sink to 22 s; wet, held out to him, between @nadia and @owen from 22 s; wet, in the tea towel, in @owen's hands from 28 s.
```
SHOT 1 · 0–5 s · medium, beside the small table, Owen in profile, Nadia's back at the sink
> @nadia washes plates in the suds at the sink, her back to @owen; @owen stands an arm's length behind her with a striped tea towel, drying one plate round and round. @owen → @nadia: at 3 s he turns the dry plate over and dries it again, his eyes on her hands (he is putting off the words).

SHOT 2 · 5–11 s · medium, three-quarter on Owen, his hands in frame, Nadia in profile at the sink
> @nadia keeps washing at the sink, her back to @owen. @owen → @nadia, his eyes on her back, his mouth closed after the last word: at 6.5 s he sets the dry plate down on the counter and grips the counter edge with both hands (his hands need to be empty to say it). 7.2–9.7 s · In English, admits it wearily to her back, the last word dropping, @owen says: {I lost the house money.}
> @nadia, listening: at 9.4 s her hands stop in the suds and the plate she holds sinks under the water (to let him finish it himself). At 9.9 s @owen's hands let go of the counter edge.

SHOT 3 · 11–16 s · chest-up, three-quarter on Nadia, Owen soft at the edge
> @nadia stands at the sink, the tap running. @nadia → @owen: at 12 s she turns off the tap and turns to face him (she needs to see his face for the answer). 12.8–14.5 s · In English, asks him sharply, wet hands on the sink, rising on the last word, @nadia says: {All of it?}
> At 14.8 s her eyes go to the folded letter on the windowsill and come back to him.

SHOT 4 · 16–20 s · chest-up, over Nadia's shoulder onto Owen
> @owen faces her an arm's length away, the tea towel in his fists. @owen → @nadia, his mouth closed after the last word. 17–18.7 s · In English, answers wearily, the towel twisting in his hands, the voice cracking on her name, @owen says: {Every cent, Nadia.}
> At 18.8 s his eyes leave hers and drop to the counter, and stay there (her look is too much for him).

SHOT 5 · 20–26 s · close-up, three-quarter on Nadia, the wet plate rising into the frame
> @nadia stands at the sink facing @owen, her hands back in the suds. @nadia → @owen: at 21 s her shoulders drop as she breathes out once, long, and she stays facing him (she decides to keep him). At 22 s she lifts a wet plate out of the suds and holds it out to him (it is the only answer she has tonight). 22.6–24.7 s · In English, tells him warmly, the plate held out, leaning hard on the first word, @nadia says: {Then dry this one.}
> After her line her mouth closes and her eyes stay on him.

SHOT 6 · 26–30 s · medium, over Nadia's shoulder onto Owen
> @owen stands facing @nadia, the tea towel open across his palms. @owen → @nadia: at 27 s he takes half a step in to her (he hears what she means). At 28 s he takes the plate in the tea towel and dries it (it is her answer).

## Why it is written this way

- The confession is played to her back: the obstacle is physical, so her turn (the tap off, the turn to him) is an event, and it plays chest-up at three-quarter. Her decision uses one channel, a breath out that drops the shoulders, which reads in the medium that holds the plate; the mouth stays out of it.
- Each delivery has one live colour and one vocal shape; each bad-news line has a held face beside it, so the voice moves and the face holds.
- Her last line gets his reaction shot: a half step in to her, then the plate taken. That shot is the scene's answer.
