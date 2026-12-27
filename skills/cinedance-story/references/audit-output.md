# Audit output

Opened from `SKILL.md` when you write an audit. The audit goes in chat, not in a file.

Use this structure:

```
SCENE/SEQUENCE: <one-line identification>

CHAIN CHECK
• Goal — <verdict + one line>
• Obstacle — <what's jeopardized + scale + verdict>
• Tactic — <forced? reasonable guess? returns info? verdict>
• Reversal — <form + present? ≥1 in sequence? verdict>
• Value Shift — <before-verdict → after-verdict per reversal; or "INERT"; trajectory note>

WEAKEST POINT: <the single element that, if fixed, recovers the most>

WHAT IF…
1. (Minimal fix — preserve the user's version) <change ONLY the single weakest point so the rest still works>
2. (Clean fix — fully works) <a version that fully works even if it departs more from the original>
3. (Optional — only if it genuinely adds something) <…>
```

The three-tier "What if" rule (the user's spec — follow exactly):
- **#1 Minimal:** start from the user's own version; change only the single weakest point so the rest of their scene still works.
- **#2 Clean:** your version that fully works, even if it departs more from the original.
- **#3 Optional:** include a third only if you feel it's genuinely necessary / adds something.

Any rewritten lines or beats in a "What if" must be delivered in **Final Draft screenplay format** (see Output formatting) so the user can paste them straight into FD.
