# Example 4 · Light comedy beat

## The scene

INT. INTERVIEW OFFICE — OVERCAST DAY. 24 s, 16:9. Priya (about 31) interviews for a job with Mr. Hale (about 58). Her gas-lift chair sinks a little every time she moves. Both play it completely seriously.

## The design

- **Event:** the interviewer's composure breaks for one snort; hers holds.
- **Priya:** wants the job; obstacle: the chair; tactic: dignity, sitting up straighter each time it sinks; task: her hands keep the folder squared, her eyes on his face through every drop; her face holds (the eyes steady on him, the mouth closed) through the whole scene, and to the cut after her punch line.
- **Hale:** wants to keep the interview by the book; hides that he saw her seat drop both times; task: his hands stay on her CV, turning the pages, so that the interview stays on paper; tell: the snort through the nose.
- **Played straight:** the humour sits in the chair and the business; nobody pulls a comic face, gasps or grins.
- **Comic timing:** set-up (the question, the first sink), a hold of about 1 s (she pushes herself up), the punch, then the reaction in its own close-up: the look to her sunken seat and back, the eyes breaking, the snort, the CV over the mouth a second later; then her reaction in her own shot.
- **Deliveries:** "asks her briskly", "answers him briskly".
- **Prop states:** the chair seat sinks twice (7.5 s, 11.6 s); the CV is read, raised over his mouth (18.6 s) and lowered (20 s).

## Form A · spec fields

Built by `scripts/acting_build.py` from the compact spec `examples/comedy.json` (`--form a` prints this block, `--form b` the Form B below). Merge into a spec that holds the people, the place with its plan and set-ups, `cast`, `dur`, `aspect` and `blocking` (shapes as in the cinedance-scene's worked example). Drop or remap the `setup` letters to your place; add a `things` record with an en/zh `name` for each `props` key. Built with the cinedance-scene engine in its default Chinese build and with `--lang en`, it gives exit 0, every acting field in the prompt, and none of the codes in `form_a.md` (checked with 1.9.0; the blocks below rebuilt with 2.1.0 on 22.11, not re-run in the scene engine).

```json
{
 "want": {
  "@priya": {
   "en": "to get the job",
   "zh": "想拿下这份工作"
  },
  "@hale": {
   "en": "to keep the interview by the book",
   "zh": "想让面试按规矩走完"
  }
 },
 "tasks": {
  "@priya": {
   "wants": {
    "en": "to get the job",
    "zh": "想拿下这份工作"
   },
   "against": {
    "en": "the chair sinking under her",
    "zh": "在她身下一次次往下沉的椅子"
   },
   "tactic": {
    "en": "her hands keep the folder squared on her knees, and each time the seat drops she pushes herself back up to his eye level",
    "zh": "她的双手把文件夹在膝上摆得端端正正，座椅每沉一次，她就把自己撑回到和他平视的高度"
   },
   "eyes": {
    "en": "on his face, steady, through every drop of the seat",
    "zh": "稳稳地看着他的脸，座椅每沉一次也一样"
   },
   "inner": {
    "en": "one good answer and the job is hers",
    "zh": "一个好回答，这份工作就是她的"
   }
  },
  "@hale": {
   "wants": {
    "en": "to keep the interview by the book",
    "zh": "想让面试按规矩走完"
   },
   "hides": {
    "en": "that he saw her seat drop both times",
    "zh": "她的座椅两次往下沉，他都看见了"
   },
   "against": {
    "en": "her chair sinking in the middle of his question",
    "zh": "他问到一半就往下沉的她的椅子"
   },
   "tactic": {
    "en": "his hands stay on her CV, turning its pages and running a finger down them, so that the interview stays on paper",
    "zh": "他的双手一直在她的简历上，翻页，手指顺着往下划，好让面试一直照着纸上走"
   },
   "eyes": {
    "en": "on the page; on her sunken seat once",
    "zh": "看着纸面；看一次她沉下去的座椅"
   },
   "inner": {
    "en": "the interview runs to the end of the page, whatever the chair does",
    "zh": "面试要照着这一页走到底，椅子怎样都一样"
   }
  }
 },
 "hides": {
  "@hale": {
   "en": "that he saw her seat drop both times",
   "zh": "她的座椅两次往下沉，他都看见了"
  }
 },
 "props": {
  "chair": {
   "states": [
    [
     {
      "en": "the seat at full height",
      "zh": "座椅升到最高"
     },
     0,
     7.5,
     {
      "en": "in front of the desk",
      "zh": "在办公桌前"
     }
    ],
    [
     {
      "en": "the seat a hand's width lower",
      "zh": "座椅低了一掌宽"
     },
     7.5,
     11.6,
     {
      "en": "in front of the desk",
      "zh": "在办公桌前"
     }
    ],
    [
     {
      "en": "the seat sunk low on its column",
      "zh": "座椅沿气杆沉得很低"
     },
     11.6,
     24,
     {
      "en": "in front of the desk",
      "zh": "在办公桌前"
     }
    ]
   ]
  },
  "cv": {
   "states": [
    [
     {
      "en": "two pages being read",
      "zh": "两页纸，正被翻看"
     },
     0,
     18.6,
     {
      "en": "in @hale's hands",
      "zh": "在 @hale 手里"
     }
    ],
    [
     {
      "en": "held up over his mouth",
      "zh": "举起来挡在他嘴前"
     },
     18.6,
     20,
     {
      "en": "in @hale's hands",
      "zh": "在 @hale 手里"
     }
    ],
    [
     {
      "en": "lowered to the desk edge",
      "zh": "放低到桌沿"
     },
     20,
     24,
     {
      "en": "in @hale's hands",
      "zh": "在 @hale 手里"
     }
    ]
   ]
  }
 },
 "beats": [
  {
   "type": "establish",
   "who": "@priya",
   "to": "@hale",
   "t": 4,
   "do": {
    "en": "@priya sits upright on the black office chair in front of the desk, a folder on her knees; @hale reads her CV behind the desk",
    "zh": "@priya 挺直地坐在办公桌前的黑色办公椅上，膝上放着一个文件夹； @hale 坐在桌后看她的简历"
   },
   "by": {
    "en": "at 2.8s she squares the folder on her knees and straightens her back",
    "zh": "2.8秒时她把膝上的文件夹摆正，挺直后背"
   },
   "why": {
    "en": "she has practised sitting this way",
    "zh": "这个坐姿她练过"
   },
   "force": {
    "size": "medium",
    "angle": "three_quarter"
   }
  },
  {
   "type": "talk",
   "who": "@hale",
   "to": "@priya",
   "t": 6,
   "thing": "chair",
   "do": {
    "en": "@hale reads from her CV; at 7.5s @priya's chair sinks a hand's width on its column with a soft hiss",
    "zh": "@hale 照着她的简历念； 7.5秒时 @priya 的椅子沿气杆沉下一掌宽，发出轻轻的嘶声"
   },
   "by": {
    "en": "at 5s he turns the page of her CV and runs a finger down it, his eyes on the page",
    "zh": "5秒时他翻过她简历的一页，一根手指顺着往下划，眼睛看着纸面"
   },
   "why": {
    "en": "it is his twentieth interview this week",
    "zh": "这是他这周的第二十场面试"
   },
   "say": [
    {
     "who": "@hale",
     "line": "Where do you see yourself in five years?",
     "how": {
      "en": "asks her briskly, reading it off the page, the last word rising",
      "zh": "干脆地问她，照着纸上念，最后一个词往上扬"
     },
     "t": 5.2
    }
   ],
   "sfx": {
    "en": "the soft hiss of the chair's gas lift at 7.5s",
    "zh": "7.5秒时椅子气杆轻轻的嘶声"
   },
   "force": {
    "setup": "B",
    "size": "medium"
   }
  },
  {
   "type": "talk",
   "who": "@priya",
   "to": "@hale",
   "t": 5,
   "thing": "chair",
   "do": {
    "en": "at 11.6s @priya's chair sinks again, lower; after her line her mouth stays closed and her eyes stay on him to the cut",
    "zh": "11.6秒时 @priya 的椅子又沉了一下，更低了；说完那句话，她的嘴一直闭着，眼睛一直看着他，直到切走"
   },
   "by": {
    "en": "at 11s she pushes herself up straight on the seat, the folder flat on her knees",
    "zh": "11秒时她撑着自己在座位上坐直，文件夹平放在膝上"
   },
   "why": {
    "en": "she will finish this interview at eye level",
    "zh": "她要平视着把这场面试走完"
   },
   "say": [
    {
     "who": "@priya",
     "line": "Higher up, ideally.",
     "how": {
      "en": "answers him briskly as the seat drops again, leaning hard on the first word",
      "zh": "座椅又往下掉时，干脆地回答他，重音压在第一个词上"
     },
     "t": 12
    }
   ],
   "face": {
    "en": "her eyes steady on him",
    "zh": "她的眼睛稳稳地看着他"
   },
   "force": {
    "size": "medium",
    "angle": "three_quarter"
   }
  },
  {
   "type": "comic",
   "who": "@hale",
   "to": "@priya",
   "t": 5,
   "peak": true,
   "key": 16.8,
   "thing": "cv",
   "do": {
    "en": "@hale sits behind the desk with her CV; at 18.6s he brings her CV up over his mouth and clears his throat behind it",
    "zh": "@hale 拿着她的简历坐在桌后； 18.6秒时他把简历举到嘴前，在纸后清了清嗓子"
   },
   "by": {
    "en": "at 16s his eyes drop to her sunken seat and come back to her face, and stay",
    "zh": "16秒时他的目光落到她沉下去的座椅上，又回到她脸上，停住"
   },
   "why": {
    "en": "the answer lands",
    "zh": "这个回答击中了他"
   },
   "turn": {
    "t": 16.8,
    "cause": {
     "en": "the laugh is coming and he is the one in charge",
     "zh": "笑快要冒出来了，而主持面试的是他"
    },
    "by": {
     "en": "his eyes break first, the lower lids rising and the outer corners creasing, his lips still held",
     "zh": "他的眼睛先松动了，下眼皮往上抬，眼角挤出细纹，嘴唇还抿着"
    }
   },
   "leak": {
    "en": "at 17.6s one snort of a laugh escapes through his nose, his shoulders jumping once",
    "zh": "17.6秒时他的鼻子里漏出一声笑的哼声，肩膀跳了一下"
   },
   "sfx": {
    "en": "one snort through the nose at 17.6s, a dry throat-clear at 18.6s",
    "zh": "17.6秒时鼻子里一声哼，18.6秒时一声干咳清嗓"
   },
   "force": {
    "setup": "E",
    "size": "close",
    "angle": "three_quarter"
   }
  },
  {
   "type": "listen",
   "who": "@priya",
   "to": "@hale",
   "t": 4,
   "do": {
    "en": "@priya sits upright on the lowered chair, the folder on her knees, her mouth closed",
    "zh": "@priya 挺直地坐在降低的椅子上，文件夹放在膝上，嘴闭着"
   },
   "by": {
    "en": "at 21s she straightens her back once more, her eyes steady on him",
    "zh": "21秒时她又一次挺直后背，眼睛稳稳地看着他"
   },
   "why": {
    "en": "her dignity is all the chair has left her",
    "zh": "椅子只给她留下了尊严"
   },
   "force": {
    "size": "chest",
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
1 · 5.2–8.9 s · @hale to @priya: {Where do you see yourself in five years?}
2 · 12–13.7 s · @priya to @hale: {Higher up, ideally.}
ACTING —
@priya needs to get the job. Her hands keep the folder squared on her knees, and each time the seat drops she pushes herself back up to his eye level (one good answer and the job is hers). @priya's eyes: on his face, steady, through every drop of the seat.
@hale needs to keep the interview by the book. His hands stay on her CV, turning its pages and running a finger down them, so that the interview stays on paper (the interview runs to the end of the page, whatever the chair does). @hale's eyes: on the page; on her sunken seat once. @hale keeps one fact back: he saw her seat drop both times; it shows once, at 17.6 s.
Both play it completely seriously.
The peak, at 16.8 s: his eyes break first, the lower lids rising and the outer corners creasing, his lips still held.
Each person plays one unbroken line through the whole clip; what they feel shows only in what they do, one reaction at a time, at real human speed.
Each line is spoken once, by its own speaker; the listener's mouth stays closed.
SOUND — the air vent hums and a phone rings in another room, under every shot; the soft hiss of the chair's gas lift at 7.5 s; one snort through the nose at 17.6 s, a dry throat-clear at 18.6 s.
PROPS — her chair: the seat at full height, in front of the desk to 7.5 s; the seat a hand's width lower, in front of the desk from 7.5 s; the seat sunk low on its column, in front of the desk from 11.6 s. Her CV: two pages being read, in @hale's hands to 18.6 s; held up over his mouth, in @hale's hands from 18.6 s; lowered to the desk edge, in @hale's hands from 20 s.
```
SHOT 1 · 0–4 s · medium, three-quarter on Priya
> @priya sits upright on the black office chair in front of the desk, a folder on her knees; @hale reads her CV behind the desk. @priya → @hale: at 2.8 s she squares the folder on her knees and straightens her back (she has practised sitting this way).

SHOT 2 · 4–10 s · medium, over Priya's shoulder onto Hale, her chair in frame
> @hale reads from her CV. @hale → @priya: at 5 s he turns the page of her CV and runs a finger down it, his eyes on the page (it is his twentieth interview this week). 5.2–8.9 s · In English, asks her briskly, reading it off the page, the last word rising, @hale says: {Where do you see yourself in five years?}
> At 7.5 s @priya's chair sinks a hand's width on its column with a soft hiss.

SHOT 3 · 10–15 s · medium, three-quarter on Priya, the chair in frame, Hale soft at the edge
> @priya → @hale, her eyes steady on him: at 11 s she pushes herself up straight on the seat, the folder flat on her knees (she will finish this interview at eye level). At 11.6 s @priya's chair sinks again, lower. 12–13.7 s · In English, answers him briskly as the seat drops again, leaning hard on the first word, @priya says: {Higher up, ideally.}
> After her line her mouth stays closed and her eyes stay on him to the cut.

SHOT 4 · 15–20 s · close-up, three-quarter on Hale alone
> @hale sits behind the desk with her CV. @hale → @priya: at 16 s his eyes drop to her sunken seat and come back to her face, and stay (the answer lands). At 16.8 s his eyes break first, the lower lids rising and the outer corners creasing, his lips still held (the laugh is coming and he is the one in charge). At 17.6 s one snort of a laugh escapes through his nose, his shoulders jumping once. At 18.6 s he brings her CV up over his mouth and clears his throat behind it.

SHOT 5 · 20–24 s · chest-up, three-quarter on Priya
> @priya sits upright on the lowered chair, the folder on her knees, her mouth closed. @priya → @hale: at 21 s she straightens her back once more, her eyes steady on him (her dignity is all the chair has left her).

## Why it is written this way

- Laugh words appear only in the one beat whose act is the laugh, and nowhere in the tasks or what he hides; the lips stay held, which keeps it a snort, and the CV reaches the mouth only after the face has read.
- The punch line and both reactions each get their own three-quarter shot (his in a close-up, because the laugh is the act); the ladder steps 0.8 s apart (16, 16.8, 17.6 s) and ends on the CV over his mouth 1 s after the snort.
- Her chair carries the joke, so her face can stay straight from first frame to last.
