# Example 3 · Silent grief

## The scene

INT. KITCHEN OF AN OLD FLAT — GREY MORNING. 25 s, 16:9. Emil (about 72) makes tea the morning after his wife's funeral. He is alone. The scene has no lines.

## The design

- **Event:** habit meets her absence, and he lets it in.
- **Emil:** wants to make the morning tea the way he always has; hides that her funeral was yesterday; task: his hands keep to the morning order (the kettle, two cups, her blue cup at her place), his eyes on the kettle and the cups.
- **Business carrying the subtext (the task of the scene):** two cups taken down by habit; her blue cup stopping in the air, his thumb along its chipped rim two seconds later; the cup set at her place with the handle turned to her chair; his hand around it.
- **A visible event every 4–5 s:** cups 3.5 s, the stop 6.5 s, the thumb 8.5 s, the cup set 11 s, facing her chair 12.5 s, the chin 15.6 s, the lids 16.4 s, the tear 17 s, the breath 18.4 s, the hand 23 s.
- **The turn in close:** one change at a time, the chin at 15.6 s, the lower lids at 16.4 s, one tear with its path at 17 s, the face held 8 s in a three-quarter close-up; the sob is a sound over the running sound of the kitchen.
- **Prop states:** the blue cup on the shelf, then in his hand from 3.5 s, then at her place from 11 s.

## Form A · spec fields

Built by `scripts/acting_build.py` from the compact spec `examples/grief.json` (`--form a` prints this block, `--form b` the Form B below). Merge into a spec that holds the people, the place with its plan and set-ups, `cast`, `dur`, `aspect` and `blocking` (shapes as in the cinedance-scene's worked example). Drop or remap the `setup` letters to your place; add a `things` record with an en/zh `name` for each `props` key. Built with the cinedance-scene engine in its default Chinese build and with `--lang en`, it gives exit 0, every acting field in the prompt, and none of the codes in `form_a.md` (checked with 1.9.0; the blocks below rebuilt with 2.1.0 on 22.11, not re-run in the scene engine).

```json
{
 "want": {
  "@emil": {
   "en": "to make the morning tea the way he always has",
   "zh": "想照每天早上的老样子泡茶"
  }
 },
 "tasks": {
  "@emil": {
   "wants": {
    "en": "to make the morning tea the way he always has",
    "zh": "想照每天早上的老样子泡茶"
   },
   "hides": {
    "en": "that her funeral was yesterday",
    "zh": "她的葬礼就在昨天"
   },
   "against": {
    "en": "her empty chair at the table",
    "zh": "桌边她那把空着的椅子"
   },
   "tactic": {
    "en": "his hands keep to the morning order: the kettle, two cups down from the shelf, her blue cup set at her place",
    "zh": "他的手照着早上的老规矩走：水壶，从架子上拿下两只杯子，把她的蓝杯子摆到她的位置上"
   },
   "eyes": {
    "en": "on the kettle and the cups; on the empty chair once",
    "zh": "看着水壶和杯子；看一次那把空椅子"
   },
   "inner": {
    "en": "she always took her tea in the blue cup",
    "zh": "她喝茶一向用这只蓝杯子"
   }
  }
 },
 "hides": {
  "@emil": {
   "en": "that her funeral was yesterday",
   "zh": "她的葬礼就在昨天"
  }
 },
 "props": {
  "cup_blue": {
   "states": [
    [
     {
      "en": "on the shelf",
      "zh": "在架子上"
     },
     0,
     3.5,
     {
      "en": "on the shelf above the counter",
      "zh": "在台面上方的架子上"
     }
    ],
    [
     {
      "en": "carried",
      "zh": "拿在手里"
     },
     3.5,
     11,
     {
      "en": "in @emil's hand",
      "zh": "在 @emil 手里"
     }
    ],
    [
     {
      "en": "at her place, the handle turned to the empty chair",
      "zh": "放在她的位置上，杯柄转向那把空椅子"
     },
     11,
     25,
     {
      "en": "on the small square table",
      "zh": "在小方桌上"
     }
    ]
   ]
  }
 },
 "beats": [
  {
   "type": "establish",
   "who": "@emil",
   "t": 5,
   "thing": "cup_blue",
   "do": {
    "en": "@emil fills the kettle at the sink and sets it on the gas",
    "zh": "@emil 在水槽接满水壶，放到煤气灶上"
   },
   "by": {
    "en": "at 3.5s he takes two cups down from the shelf, a white one and the blue one with the chipped rim",
    "zh": "3.5秒时他从架子上拿下两只杯子，一只白的，一只杯沿缺了口的蓝杯子"
   },
   "why": {
    "en": "his hands have done it every morning for forty years",
    "zh": "四十年来每天早上他的手都这么做"
   }
  },
  {
   "type": "detail",
   "who": "@emil",
   "t": 5,
   "thing": "cup_blue",
   "do": {
    "en": "@emil carries the two cups toward the small table; at 6.5s his hand stops in the air with the blue cup, halfway to the table; at 8.5s his thumb runs once along the chipped rim",
    "zh": "@emil 端着两只杯子走向小桌； 6.5秒时他拿着蓝杯子的手停在半空，离桌子还有一半； 8.5秒时他的拇指沿着缺口的杯沿抚过一次"
   },
   "by": {
    "en": "at 6.5s his hand stops in the air with the blue cup, halfway to the table",
    "zh": "6.5秒时他拿着蓝杯子的手停在半空，离桌子还有一半"
   },
   "why": {
    "en": "it is her cup",
    "zh": "那是她的杯子"
   },
   "force": {
    "size": "insert"
   }
  },
  {
   "type": "alone",
   "who": "@emil",
   "t": 4,
   "thing": "cup_blue",
   "do": {
    "en": "@emil turns from the counter to the small table, the blue cup in his hand",
    "zh": "@emil 从台面转向小桌，蓝杯子在手里"
   },
   "by": {
    "en": "at 11s he sets the blue cup down at her place, its handle turned toward the empty chair",
    "zh": "11秒时他把蓝杯子放在她的位置上，杯柄转向那把空椅子"
   },
   "why": {
    "en": "that is how she liked it",
    "zh": "她一向喜欢这样放"
   },
   "leak": {
    "en": "at 12.5s he turns to face the empty chair and stays there",
    "zh": "12.5秒时他转身面对那把空椅子，就那样停着"
   },
   "force": {
    "setup": "D",
    "size": "chest",
    "angle": "three_quarter"
   }
  },
  {
   "type": "alone",
   "who": "@emil",
   "t": 8,
   "peak": true,
   "key": 17,
   "do": {
    "en": "@emil sits on the near chair across from the blue cup, his hands on his knees; at 15.6s his chin puckers once and steadies; at 16.4s the lower lids fill, and stay",
    "zh": "@emil 坐在蓝杯子对面近处的椅子上，双手放在膝盖上； 15.6秒时他的下巴皱了一下，又稳住； 16.4秒时下眼皮蓄满，就那样停着"
   },
   "by": {
    "en": "at 17s one tear spills over his near lower lid and runs down his cheek to the jaw",
    "zh": "17秒时一滴泪从他近侧的下眼皮溢出，顺着脸颊流到下巴"
   },
   "why": {
    "en": "forty years of mornings end here",
    "zh": "四十年的早晨到这里结束了"
   },
   "sfx": {
    "en": "his breath catches at 18.4s, one stifled sob at 18.8s, a long breath out through the mouth at 20.2s",
    "zh": "18.4秒时他的呼吸一顿，18.8秒时一声压住的抽泣，20.2秒时用嘴长长地呼出一口气"
   },
   "force": {
    "setup": "B",
    "size": "close",
    "angle": "three_quarter"
   }
  },
  {
   "type": "alone",
   "who": "@emil",
   "t": 3,
   "do": {
    "en": "@emil sits across from the blue cup",
    "zh": "@emil 坐在蓝杯子对面"
   },
   "by": {
    "en": "at 23s he lays his open hand around the blue cup and leaves it there",
    "zh": "23秒时他张开手拢住蓝杯子，手就留在那里"
   },
   "why": {
    "en": "it is the nearest he can come to holding her hand",
    "zh": "这是他离握住她的手最近的一次"
   },
   "force": {
    "setup": "D",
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
ACTING —
@emil needs to make the morning tea the way he always has. His hands keep to the morning order: the kettle, two cups down from the shelf, her blue cup set at her place (she always took her tea in the blue cup). @emil's eyes: on the kettle and the cups; on the empty chair once. @emil keeps one fact back: her funeral was yesterday; it shows once, at 12.5 s.
The peak, at 17 s: one tear spills over his near lower lid and runs down his cheek to the jaw.
Each person plays one unbroken line through the whole clip; what they feel shows only in what they do, one reaction at a time, at real human speed.
SOUND — the kettle ticking as it heats on the gas and the clock on the wall, under every shot; his breath catches at 18.4 s, one stifled sob at 18.8 s, a long breath out through the mouth at 20.2 s.
PROPS — the blue cup: on the shelf, on the shelf above the counter to 3.5 s; carried, in @emil's hand from 3.5 s; at her place, the handle turned to the empty chair, on the small square table from 11 s.
```
SHOT 1 · 0–5 s · medium, profile at the counter
> @emil fills the kettle at the sink and sets it on the gas. @emil: at 3.5 s he takes two cups down from the shelf, a white one and the blue one with the chipped rim (his hands have done it every morning for forty years).

SHOT 2 · 5–10 s · insert, the blue cup in his hand
> @emil carries the two cups toward the small table. @emil: at 6.5 s his hand stops in the air with the blue cup, halfway to the table (it is her cup). At 8.5 s his thumb runs once along the chipped rim.

SHOT 3 · 10–14 s · chest-up, three-quarter from the far side of the table
> @emil turns from the counter to the small table, the blue cup in his hand. @emil: at 11 s he sets the blue cup down at her place, its handle turned toward the empty chair (that is how she liked it). At 12.5 s he turns to face the empty chair and stays there.

SHOT 4 · 14–22 s · close-up, three-quarter, past the back of the empty chair
> @emil sits on the near chair across from the blue cup, his hands on his knees. @emil: at 15.6 s his chin puckers once and steadies. At 16.4 s the lower lids fill, and stay. At 17 s one tear spills over his near lower lid and runs down his cheek to the jaw (forty years of mornings end here).

SHOT 5 · 22–25 s · medium, three-quarter from the far side of the table
> @emil sits across from the blue cup. @emil: at 23 s he lays his open hand around the blue cup and leaves it there (it is the nearest he can come to holding her hand).

## Why it is written this way

- The tear is asked for by name, with its second and its path; before 15.6 s the shot text holds no word about eyes and water.
- The stopped hand changes after two seconds (the thumb on the chipped rim), so it reads as thought, never as a frozen pose.
- The sob and the breath are sounds with seconds, over a sound bed that runs through the whole scene; the turn plays in a three-quarter close-up with the eyeline passing beside the lens.
