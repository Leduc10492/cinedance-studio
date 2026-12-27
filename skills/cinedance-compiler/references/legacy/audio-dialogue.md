# Audio and dialogue
Write only sound and dialogue explicitly present in the current render interval. A full script may explain context but never authorizes dialogue, sound, voice-over, music, or subtitles from another interval. Include an earlier line only when the user explicitly authorizes it as non-playing prior audio context.

## Source-provenance gate

An audible item may be introduced only by:

- the current selected interval
- an approved internal shot plan for that interval

A first-frame continuity state or a minimal local guard for a diagnosed failure may constrain the timing, source, synchronization, or suppression of an already authorized audible item. Neither one authorizes new dialogue, ambience, effects, music, narration, or offscreen voice.

Do not carry in later dialogue, earlier ambience, an absent character's voice, unrequested narration or music, old-prompt audio, or counterfactual states such as `has not replied yet`.

## Exact dialogue

- Speak only dialogue supplied verbatim by the user or current-interval script, or reliably transcribed from reference audio explicitly assigned to dialogue content. Ask instead of guessing an uncertain word.
- Enclose each line in `{}` with only spoken text inside (see Content markers); preserve a user-specified schema or dialogue notation.
- Preserve wording exactly. Do not translate, polish, correct, complete fragments, expand, or add names, interjections, ad-libs, or replies.
- Treat a user-approved translation as new authorized dialogue.
- Speak a character name only when it already appears inside the authorized line.
- When the source says only `he apologizes` or `she tries to speak`, render visible performance or ask for the line; never invent words.

Use this form:

```text
@SPEAKER + visible trigger or authored time + optional delivery + {verbatim dialogue}
```

Example:

```text
SHOT 1 手指停住之后，@WOMAN 用低而稳的声音说：{我知道。}
```

## Language, speaker, and lip sync

- Write the prompt body in Simplified Chinese, including the speaker, trigger, and delivery around a line; the dialogue itself stays in its source language, character for character. The Chinese body never makes Chinese the spoken language.
- The spoken language is the language of the lines the user or script supplied (recorded in the brief). Never translate a line to match the body; a translation is new dialogue that only the user can approve.
- When the spoken language is not Chinese, the Chinese body is itself a multilingual ambiguity: state the spoken language once at the top of `AUDIO`, for example 「全片对白用英语说，按 {} 里的原文逐字说出，不翻译成中文。」 When the lines are Chinese, no label is needed. Name a language in any other case only when the user specifies it.
- Never infer language variety or accent from text, appearance, location, or filename. Bind a specified accent to one exact speaker.
- Bind every spoken line to one speaker and one clear trigger.
- Bind speech-shaped lip sync to the assigned speaker and line. Preserve authored silent mouth reactions or breathing; they do not authorize invented words or voice.
- Allow overlapping spoken lip sync only when overlapping dialogue is explicit.
- In a dialogue-free interval, do not invent speaking mouth motion, voice-over, narration, or offscreen voice. Keep explicitly authored silent mouthing or non-vocal mouth actions in the visible performance.
- Write speaking, delivery, lip-sync, and listener-silence instructions only in `AUDIO`. Keep `SHOT` or `SEGMENT` limited to the visible trigger and non-vocal reaction.

## Sound, ambience, music, and audio references

- Include only sounds with a clear source inside the current interval, or sounds explicitly requested by the user.
- For ambience, identify the spatial source and useful distance. For an effect, bind the sound to the exact action and trigger, and to the contact point when contact produces it.
- Identify music as diegetic music or non-diegetic score and name its source when diegetic. Never convert ambience into music or add a score automatically.
- Ambience may duck naturally under dialogue when clarity is needed; do not invent studio, microphone, or mixing specifications.
- Assign each reference audio exactly one or more explicitly approved duties: dialogue content, speaker timbre, music, ambience, sound effect, or action or edit rhythm. It controls nothing else. When several source speakers, spans, sounds, or cues exist, map the chosen source element to the exact output speaker, line, sound, execution block, or cut. For rhythm duties, keep actions in `SHOT` or `SEGMENT` and cuts in `FORMAT MODE`; use `AUDIO` only to map named audio cues or beats to those blocks or cuts.

## Content markers

Markers are required, not optional. In the default format:

- dialogue: `{}` around every spoken line, with only the spoken words inside
- sound effects: `<>` around every effect bound to an action, contact, or trigger (a door latch, an umbrella opening, a phone buzz, cloth rustling)
- music: `()` around the music, only when music is authorized
- subtitles or exact visible text: `【】`

Ambience beds, room tone, silence, and statements such as 无对白、无配乐 stay unmarked. Use a marker only for content of its type that is present; never write an empty marker.

Use the half-width ASCII characters exactly as shown, in every prompt language. Never substitute 「」, “”, 『』, or full-width （）＜＞｛｝: a line in 「来了。」 is a quotation in the Chinese body, not a marked line. Follow a user-specified schema or literal notation instead when one is provided.

These are platform-neutral content delimiters inside the written prompt, not claims that a target model exposes matching control syntax. Inside `<>`, write character names and `@tags` normally.

Example:

```text
AUDIO
冷风持续吹过屋顶，低而稳。SHOT 1 航放下手臂抱住膝盖时，<外套布料一声轻轻的摩擦>。SHOT 3 约第 8 秒，灯小声、气声多于实声地说：{来了。} 只有灯的嘴在动，口型和这一句同步；航全程闭着嘴。无配乐。
```

## Subtitles and visible text

- Dialogue does not create subtitles automatically.
- Use `【】` only when the user requests subtitles or exact visible text, and preserve the supplied text exactly. Put subtitles in `AUDIO`; put non-subtitle visible text in the relevant `SHOT` or `SEGMENT` at its first appearance.
- When dialogue is present and subtitle suppression materially needs locking, place `画面上不出现字幕和说话人标注。` beside the affected line; do not expand it into a general negative list.
- Use a prepared image asset or post-production for story-critical long text, complex layouts, formulas, or product specifications.

## Timing

- Preserve authored onset, duration, and cutoff for dialogue, ambience, effects, music, subtitles, and reference-audio rhythm. When only total duration is known, align them to a visible trigger or named execution block instead of inventing exact seconds.
- Ensure the line can finish naturally within the current action and interval. If it is clearly too long, ask whether to shorten, extend, or split it; never delete words silently.
- Only the quoted line is spoken: no extra words, ad-libs, narration, or names that are not inside the line. A character who is not speaking keeps the lips closed and listens; no offscreen voice unless specified.
- When clean dialogue is needed, the ambience ducks under the line and the voice is close, clean, and controlled: 「说话时环境声压低，人声近而干净。」
- When a line needs space around it (a line that lands on a beat, several lines in one clip, or lines that overlapped in earlier generations), keep at least one second of silence before and after it: 「这句台词前后各留至少 1 秒安静。」
- When the line must start at once, it begins within the first 0.3 seconds of its shot: 「镜头开始 0.3 秒内她就开口。」

## Prior audio context

Only when the user explicitly supplies or approves an earlier line for emotional continuity, write:

```text
仅作前情声音背景，不进入画面：{逐字的前一句台词}
```

Do not replay it or allow mentioned people, objects, or events to enter the current image.

## AUDIO section

In the default format, place approved dialogue, voice, ambience, effects, music, reference-audio duties, prior audio context, and local subtitle or audio locks in one English-titled section:

```text
AUDIO
```

Write the section body in the prompt language while preserving verbatim dialogue, `@tags`, visible text, and technical strings. Use a shot label, authored time, or brief visible trigger only when needed for synchronization. Keep `AUDIO` for an active audio-reference duty or explicitly authorized prior audio context even when neither plays. Otherwise omit the section when the current interval has neither approved audible content nor a material audio or subtitle boundary. Never fill it for structural completeness.
## Final check
Check affected audio once: verbatim sourced dialogue, assigned speakers and triggers, no unapproved speech, preserved silent performance, no inferred accent, current sound sources, action synchronization, authored timing, limited audio-reference duties, authorized subtitles, and no neighboring-scene leakage. Keep analysis, QA, and material missing-input notes outside copyable generation text; use the main skill's delivery rule.
