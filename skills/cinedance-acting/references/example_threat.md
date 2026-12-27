# Example 2 · Quiet threat

## The scene

INT. TRATTORIA DINING ROOM — NIGHT, AFTER CLOSING. 26 s, 16:9. Vittorio (about 63), the owner, counts the till at the corner table. Luka (about 25), his waiter since he was a boy, stacks chairs. The till is short; Luka took the money.

## The design

- **Event:** the boy learns the old man knows, and gives in.
- **Vittorio:** wants the boy to put the money back himself; obstacle: love for him; tactic: hospitality as an order, carried by his hands (the boy's glass kept full, the money left between them); his warm lines get a held face (the eyes steady on the boy, the mouth closed after the last word), never a smile.
- **Luka:** wants to get out of the door tonight; hides the theft; tell: dry palms wiped down the apron, twice; tactic: hands busy with the chairs and the apron, a waiter with work to finish.
- **Status:** Vittorio sits and pours; Luka stands, then perches on the edge of the chair; the old man's two fingers reach his collar.
- **Business carrying the subtext:** the stack squared (the count is done), the glass poured and slid (a guest drinks), the glass turned toward the boy (drink it), the chair set down (he gives up leaving), the glass drunk (he gives in).
- **Deliveries:** "invites him warmly", "answers briskly", "tells him warmly". The threat sits in the warmth.

## Form A · spec fields

Built by `scripts/acting_build.py` from the compact spec `examples/threat.json` (`--form a` prints this block, `--form b` the Form B below). Merge into a spec that holds the people, the place with its plan and set-ups, `cast`, `dur`, `aspect` and `blocking` (shapes as in the cinedance-scene's worked example). Drop or remap the `setup` letters to your place; add a `things` record with an en/zh `name` for each `props` key. Built with the cinedance-scene engine in its default Chinese build and with `--lang en`, it gives exit 0, every acting field in the prompt, and none of the codes in `form_a.md` (checked with 1.9.0; the blocks below rebuilt with 2.1.0 on 22.11, not re-run in the scene engine).

```json
{
 "want": {
  "@vittorio": {
   "en": "to make the boy put the money back himself",
   "zh": "想让这孩子自己把钱放回去"
  },
  "@luka": {
   "en": "to get out of the door tonight",
   "zh": "想今晚就走出这扇门"
  }
 },
 "tasks": {
  "@vittorio": {
   "wants": {
    "en": "to make the boy put the money back himself",
    "zh": "想让这孩子自己把钱放回去"
   },
   "against": {
    "en": "the boy's years at his tables since the age of fifteen",
    "zh": "这孩子从十五岁起在他店里端盘子的这些年"
   },
   "tactic": {
    "en": "his hands keep the boy's glass full and turned toward the boy, and leave the money on the table between them",
    "zh": "他的手让这孩子的酒杯一直满着、朝着这孩子，钱就留在两人之间的桌上"
   },
   "eyes": {
    "en": "steady on the boy; on the banknotes while he counts",
    "zh": "稳稳地看着这孩子；点钱时看着钞票"
   },
   "inner": {
    "en": "the boy puts it back tonight, and everything stays as it was",
    "zh": "这孩子今晚把钱放回去，一切就照旧"
   }
  },
  "@luka": {
   "wants": {
    "en": "to get out of the door tonight",
    "zh": "想今晚就走出这扇门"
   },
   "hides": {
    "en": "that he took the money from the till",
    "zh": "钱是他从钱箱里拿的"
   },
   "against": {
    "en": "the glass the old man poured him and the order to sit",
    "zh": "老人给他倒好的酒和那句叫他坐下的话"
   },
   "tactic": {
    "en": "his hands keep busy with the chairs and his apron, so that the old man sees a waiter with work to finish",
    "zh": "他的手一直忙着椅子和围裙，好让老人看到一个还有活要干的伙计"
   },
   "eyes": {
    "en": "on the chairs and the front door; on the old man's hands, then the full glass",
    "zh": "看着椅子和前门；看着老人的手，再看那杯满的酒"
   },
   "inner": {
    "en": "if he sits down, the old man will ask",
    "zh": "他一坐下，老人就会问"
   }
  }
 },
 "hides": {
  "@luka": {
   "en": "that he took the money from the till",
   "zh": "钱是他从钱箱里拿的"
  }
 },
 "props": {
  "tray": {
   "holder": null
  },
  "glasses": {
   "states": [
    [
     {
      "en": "empty, side by side",
      "zh": "空的，并排放着"
     },
     0,
     6.2,
     {
      "en": "on the corner table by the bottle",
      "zh": "在角落桌上，酒瓶旁边"
     }
    ],
    [
     {
      "en": "one full in front of each chair",
      "zh": "每把椅子前各有一杯满的"
     },
     6.2,
     24.4,
     {
      "en": "on the corner table",
      "zh": "在角落桌上"
     }
    ],
    [
     {
      "en": "full, lifted to drink",
      "zh": "满的，举起来喝"
     },
     24.4,
     26,
     {
      "en": "in @luka's hands",
      "zh": "在 @luka 手里"
     }
    ]
   ]
  }
 },
 "beats": [
  {
   "type": "establish",
   "who": "@vittorio",
   "to": "@luka",
   "t": 5,
   "thing": "tray",
   "do": {
    "en": "@vittorio sits at the corner table counting banknotes from the steel cash tray into small stacks; across the room @luka lifts chairs onto the tables, one by one",
    "zh": "@vittorio 坐在角落的桌边，把钢制钱盘里的钞票点成一小叠一小叠；屋子另一头， @luka 把椅子一把一把架到桌上"
   },
   "by": {
    "en": "at 3.5s he lays the last note on its stack and taps the stack square, twice, his eyes on the notes",
    "zh": "3.5秒时他把最后一张钞票放到那叠上，把那叠敲齐，敲两下，眼睛看着钞票"
   },
   "why": {
    "en": "the count is done and he knows the number",
    "zh": "钱点完了，数目他心里有数"
   },
   "force": {
    "setup": "D",
    "size": "medium",
    "angle": "three_quarter"
   }
  },
  {
   "type": "talk",
   "who": "@vittorio",
   "to": "@luka",
   "t": 5,
   "thing": "glasses",
   "do": {
    "en": "@vittorio sits at the corner table; @luka holds an upturned chair in both hands; at 8.6s @luka sets the chair back down on its legs",
    "zh": "@vittorio 坐在角落的桌边； @luka 双手拿着一把倒过来的椅子； 8.6秒时 @luka 把椅子翻正放回地上"
   },
   "by": {
    "en": "at 6.2s he pours red wine into both glasses and slides one across to the empty chair facing him",
    "zh": "6.2秒时他往两只杯子里倒上红酒，把一杯推到对面那把空椅子前"
   },
   "why": {
    "en": "a guest at his table drinks",
    "zh": "到他桌上的客人就得喝一杯"
   },
   "say": [
    {
     "who": "@vittorio",
     "line": "Sit. Drink with me.",
     "how": {
      "en": "invites him warmly while he pours, the last word dropping",
      "zh": "一边倒酒一边温暖地请他，最后一个词往下落"
     },
     "t": 6.8
    }
   ],
   "face": {
    "en": "his eyes steady on the boy, his mouth closed after the last word",
    "zh": "他的眼睛稳稳地看着这孩子，说完最后一个词嘴就合上"
   },
   "force": {
    "setup": "B",
    "size": "medium"
   }
  },
  {
   "type": "talk",
   "who": "@luka",
   "to": "@vittorio",
   "t": 6,
   "do": {
    "en": "@luka sits on the front edge of the chair across the corner table from @vittorio, his apron still tied",
    "zh": "@luka 坐在角落桌对面那把椅子的前沿，正对 @vittorio ，围裙还系着"
   },
   "by": {
    "en": "at 11.2s he perches on the front edge of the chair, his knees turned toward the front door",
    "zh": "11.2秒时他只坐在椅子前沿，膝盖朝着前门"
   },
   "why": {
    "en": "he needs to be up and gone at the first chance",
    "zh": "他要一有机会就起身走人"
   },
   "say": [
    {
     "who": "@luka",
     "line": "I should finish the chairs.",
     "how": {
      "en": "answers briskly, half rising from the chair, a fraction too fast",
      "zh": "干脆地回答，从椅子上半站起来，快了半拍"
     },
     "t": 12
    }
   ],
   "leak": {
    "en": "at 14.8s he wipes his dry palms down the front of his apron, twice",
    "zh": "14.8秒时他在围裙前面擦干燥的手掌，擦两下"
   },
   "listens": {
    "who": "@vittorio",
    "wants": {
     "en": "to let the boy hear his own excuse",
     "zh": "想让这孩子听清自己的借口"
    },
    "by": {
     "en": "at 13.6s he turns the full glass a quarter turn toward @luka",
     "zh": "13.6秒时他把那杯满的酒朝 @luka 转了四分之一圈"
    }
   },
   "force": {
    "size": "chest",
    "angle": "deep_34"
   }
  },
  {
   "type": "talk",
   "who": "@vittorio",
   "to": "@luka",
   "t": 6,
   "peak": true,
   "key": 17.5,
   "do": {
    "en": "@vittorio sits across the corner table from @luka, the stacks of banknotes between them; after his line his mouth closes; at 20.6s his hand returns to the banknotes",
    "zh": "@vittorio 隔着角落的桌子坐在 @luka 对面，几叠钞票在两人之间；说完那句话他的嘴合上； 20.6秒时他的手回到钞票上"
   },
   "by": {
    "en": "at 17.5s he reaches across the table and straightens the collar of @luka's shirt with two fingers, his eyes steady on the boy",
    "zh": "17.5秒时他隔着桌子伸手，用两根手指把 @luka 的衬衫领子抚平，眼睛稳稳地看着这孩子"
   },
   "why": {
    "en": "he has done it since the boy was fifteen",
    "zh": "这孩子十五岁起他就这么做"
   },
   "say": [
    {
     "who": "@vittorio",
     "line": "The till's short, Luka.",
     "how": {
      "en": "tells him warmly, two fingers on his collar, leaning hard on his name",
      "zh": "温暖地告诉他，两根手指搭在他领子上，重音压在他的名字上"
     },
     "t": 18.4
    }
   ],
   "force": {
    "size": "close",
    "angle": "ots"
   }
  },
  {
   "type": "listen",
   "who": "@luka",
   "to": "@vittorio",
   "t": 4,
   "thing": "glasses",
   "do": {
    "en": "@luka sits on the front edge of the chair, his hands around the full glass",
    "zh": "@luka 坐在椅子前沿，双手捧着那杯满的酒"
   },
   "by": {
    "en": "at 23s his hands tighten around the full glass and stay there",
    "zh": "23秒时他的双手把那杯满的酒握紧，就那样停着"
   },
   "why": {
    "en": "the old man has known all along",
    "zh": "老人一直都知道"
   },
   "turn": {
    "t": 24.4,
    "cause": {
     "en": "he takes the old man's terms",
     "zh": "他接受了老人的条件"
    },
    "by": {
     "en": "he lifts the glass in both hands and drinks",
     "zh": "他双手举起酒杯喝下去"
    }
   },
   "force": {
    "size": "medium",
    "angle": "three_quarter"
   }
  }
 ]
}
```

## Form B · paragraphs for a hand-written prompt

The head block sits near the top of the prompt; each shot's paragraph goes inside that shot, after its framing.

```
LINES — word for word, each spoken once, by its own speaker:
1 · 6.8–8.9 s · @vittorio to @luka: {Sit. Drink with me.}
2 · 12–14.5 s · @luka to @vittorio: {I should finish the chairs.}
3 · 18.4–20.5 s · @vittorio to @luka: {The till's short, Luka.}
ACTING —
@vittorio needs to make the boy put the money back himself. His hands keep the boy's glass full and turned toward the boy, and leave the money on the table between them (the boy puts it back tonight, and everything stays as it was). @vittorio's eyes: steady on the boy; on the banknotes while he counts.
@luka needs to get out of the door tonight. His hands keep busy with the chairs and his apron, so that the old man sees a waiter with work to finish (if he sits down, the old man will ask). @luka's eyes: on the chairs and the front door; on the old man's hands, then the full glass. @luka keeps one fact back: he took the money from the till; it shows once, at 14.8 s.
The peak, at 17.5 s: he reaches across the table and straightens the collar of @luka's shirt with two fingers, his eyes steady on the boy.
Each person plays one unbroken line through the whole clip; what they feel shows only in what they do, one reaction at a time, at real human speed.
Each line is spoken once, by its own speaker; the listener's mouth stays closed.
SOUND — a fridge motor in the kitchen and a car passing in the street, under every shot.
PROPS — the two glasses: empty, side by side, on the corner table by the bottle to 6.2 s; one full in front of each chair, on the corner table from 6.2 s; full, lifted to drink, in @luka's hands from 24.4 s.
```
SHOT 1 · 0–5 s · medium, three-quarter on Vittorio from behind the guest chair
> @vittorio sits at the corner table counting banknotes from the steel cash tray into small stacks; across the room @luka lifts chairs onto the tables, one by one. @vittorio → @luka: at 3.5 s he lays the last note on its stack and taps the stack square, twice, his eyes on the notes (the count is done and he knows the number).

SHOT 2 · 5–10 s · medium, over Luka's shoulder onto Vittorio
> @vittorio sits at the corner table; @luka holds an upturned chair in both hands. @vittorio → @luka, his eyes steady on the boy, his mouth closed after the last word: at 6.2 s he pours red wine into both glasses and slides one across to the empty chair facing him (a guest at his table drinks). 6.8–8.9 s · In English, invites him warmly while he pours, the last word dropping, @vittorio says: {Sit. Drink with me.}
> At 8.6 s @luka sets the chair back down on its legs.

SHOT 3 · 10–16 s · chest-up, deep three-quarter on Luka, Vittorio soft at the edge
> @luka sits on the front edge of the chair across the corner table from @vittorio, his apron still tied. @luka → @vittorio: at 11.2 s he perches on the front edge of the chair, his knees turned toward the front door (he needs to be up and gone at the first chance). 12–14.5 s · In English, answers briskly, half rising from the chair, a fraction too fast, @luka says: {I should finish the chairs.}
> @vittorio, listening: at 13.6 s he turns the full glass a quarter turn toward @luka (to let the boy hear his own excuse). At 14.8 s @luka wipes his dry palms down the front of his apron, twice.

SHOT 4 · 16–22 s · close-up, over Luka's shoulder onto Vittorio, his two fingers at the boy's collar
> @vittorio sits across the corner table from @luka, the stacks of banknotes between them. @vittorio → @luka: at 17.5 s he reaches across the table and straightens the collar of @luka's shirt with two fingers, his eyes steady on the boy (he has done it since the boy was fifteen). 18.4–20.5 s · In English, tells him warmly, two fingers on his collar, leaning hard on his name, @vittorio says: {The till's short, Luka.}
> After his line his mouth closes. At 20.6 s his hand returns to the banknotes.

SHOT 5 · 22–26 s · medium, three-quarter on Luka, the glass in his hands
> @luka sits on the front edge of the chair, his hands around the full glass. @luka → @vittorio: at 23 s his hands tighten around the full glass and stay there (the old man has known all along). At 24.4 s he lifts the glass in both hands and drinks (he takes the old man's terms).

## Why it is written this way

- The threat lives in ordinary hospitality done close to the partner, with warm deliveries; the held face beside them keeps the warmth from turning into a smile.
- The threatened person's tell is in the hands, framed at medium; his reaction to the key line gets its own medium at three-quarter (the glass is a prop act): his hands tightening on the glass, then the drink that settles it.
- Every business changes on its beat: the chair set down, the glass turned, the collar straightened, the glass drunk.
