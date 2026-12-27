# Fight choreography

Use when a shot contains a fight, a strike exchange, or a takedown. For martial-art-specific choreography (Jeet Kune Do, Wing Chun), load the `cinedance-fight` skill in this plugin and use its beats; this module holds only the controls that keep any fight readable for a video model.

## Fight style lock

State once, in Chinese, inside the first fight shot, the limits the whole fight obeys. It is a sentence in that shot, not a separate section and not a line repeated at the end of the prompt. Choose only what the fight needs:

- strike vocabulary: which kinds of strikes exist (for example short straight punches launched from the guard, low kicks below the belt)
- exception counts: exactly how many leaps, knees, throws, or other large moves occur, and when
- guard and stillness: where the hands rest between exchanges; the first visible motion of a limb is the strike itself, launched from where the hands already rest. Word every limit as what does happen; naming a wind-up or a high kick in a prohibition tends to summon it
- bystanders: whether a crowd is present, and the clear gap that stays between the crowd and the fighters

## Readable exchanges

- One exchange per shot: stillness, the attack, the answer (an interception plus a burst of at most one to three actions), the reaction, stillness again. This is the "one decisive exchange" of `coverage-patterns.md`, and what `cinedance-fight` calls two to four beats. A generation carries one exchange unless the user asks for a longer fight; then give each exchange its own shot and cut at the stillness.
- In fast close-up coverage, narrow further to one hit per shot: one approach, one contact, one reaction, then cut.
- Name the target and the visible reaction for every contact: what is hit, how the body answers, where it ends.
- In a group fight, give each opponent a distinct entry, a distinct way of failing, and a fixed screen position, so the audience can count them.
- Keep the camera behavior explicit: locked or tracking for clarity, violent handheld for chaos; bumps and whips are camera events, not character events.

## Performance in fights

A fighter's performance is in the eyes and the economy of motion: where the eyes go before each strike, and the stillness between exchanges. Write it inline in the shot by default (one sentence on what the fighter is reading in the opponent before the strike). Each fighter's want and task go through `cinedance-acting`; the strikes stay on the cards (`cinedance-fight`).
