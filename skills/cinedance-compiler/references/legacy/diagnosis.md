# D2 诊断 Diagnose: risk checklist

Run this before writing: on the brief before the design stage, and again on the design draft for risks the design itself created (doors, prop handoffs, cuts, light changes). For every risk that exists, plan one short, direct lock: a positive statement inside the shot or section it protects, plus a local "no X" only when the failure is likely. Add no lock for a risk that does not exist, and never collect locks into a generic negative list.

The locks below are examples of form. Write them in Simplified Chinese, in the shot where they act.

## Checklist

| # | Risk | Lock (where it goes) |
|---|---|---|
| 1 | The first frame is empty, a required subject appears late, or the clip opens on a useless establishing frame | SHOT 1 states who is in frame from the first frame and where: 「第一帧画面里就有她和猫，各在各的位置，空间关系一眼看得清。」 |
| 2 | A subject drifts away from its landmark | A physical anchor from the weak-word table in `spatial-blocking-continuity.md`: 「一只手一直按在烧焦的引擎盖上」「背靠着玻璃墙」 |
| 3 | A gaze line reverses | The gaze target and screen side: 「她的视线一直落在画面左侧的猫身上」 |
| 4 | Body orientation is ambiguous: coming in or going out, facing the camera or away | Facing relative to the camera and direction of travel: 「她背对镜头，把门推开，向门外走出去」 |
| 5 | Left and right flip, or the camera takes the wrong side | Camera side and screen-left/right mapping in each shot that could flip |
| 6 | The lens drifts to a comfortable middle | One field-of-view block from `camera-optics.md` per shot, chosen by content type |
| 7 | The light goes flat front-lit, or a night scene goes grey | The lighting lock in `lighting.md`: source, direction, camera side, lit and shadow sides, exposure priority |
| 8 | A light change inside the clip is not carried forward (lights switched off, a door opening on light, a passing car) | Prefer no light change the story does not need. If it stays, every later shot that shows that light states the new state, and the `STYLE PREFIX` describes only light that is true in every shot |
| 9 | Too much prose overwrites a reference, or a stale @tag slips in | Duties in `ACTIVE REFERENCES`; minimum identity anchors |
| 10 | The model adds extra or duplicate subjects | The count, positively: 「画面里只有她一个人」 |
| 11 | A prop sits in the wrong hand, or a prop given away comes back | What each hand holds, and the giver's empty hands in the next shot that shows them |
| 12 | An absence cannot be read at that size (no umbrella, empty hands, getting wet), so the model fills in the default prop | Show the absence in a shot close enough to read it; keep the giver out of the wide shot that features the prop, or out of the frame entirely |
| 13 | Motion goes floaty or weightless | Contact, weight, and follow-through from `action-physics.md` |
| 14 | A line starts at the wrong time, or a silent character moves their lips | The dialogue timing rules in `audio-dialogue.md` |
| 14a | A line gets translated, or is spoken in the body's language instead of its own | Lines verbatim in `{}`; when they are not Chinese, 「全片对白用英语说，按 {} 里的原文逐字说出，不翻译成中文。」 at the top of `AUDIO` |
| 14b | Content markers are missing or replaced (「」 for a line, a sound effect unmarked) | `{}` for lines, `<>` for sound effects, `()` for music, half-width |
| 15 | A location reference is used as framing instead of geography | Bind the location reference to geography, materials, and light only |
| 16 | A cut resets continuity, or several shots melt into one continuous morph | Each `SHOT` opens with its new size and angle, then the inherited state |
| 17 | A locative word is ambiguous (门内、里面、旁边、附近) | The weak-word table in `spatial-blocking-continuity.md` |
| 18 | One shot carries too many actions | The time budget in `shot-design.md` |
| 19 | The `STYLE PREFIX` carries a scene prop, a specific light source, or a changing state | The writing rules in `style-prefix.md` |

Beyond the list, picture for each shot the image a video model has most often seen for its wording and staging. Where that image differs from the intent, treat it as a risk and lock it.

## Output

In the pipeline, write `03-diagnosis.md`:

```text
| # | 风险 | 存在？ | 需要的锁定 | 放在哪 |
```

List only risks that exist or are marked "设计后再查", then one line: 「其余风险不存在」. Outside the pipeline, keep the result internal.
