---
name: cinedance-codex
description: CineDance Studio · 仅在用户指定由 Codex CLI 接手 D3 编译、或做独立 D4 审片时，通过 codex_handoff.py 执行分会话协作。
---

# cinedance-codex

**Host scope.** Only launch a second session when the user has requested delegation. Use `--dry-run` to check paths and the handoff without starting another model. Treat the packaged reviewer document as a rubric, not a registered host agent.

File-first, session-isolated collaboration between the **host director** (story, mood, shot ledger, treatment, final decisions) and **Codex CLI** (`codex exec`) for deterministic engine execution and cross-model quality review.

## Four Rules

1. **File-first handoff.** Before invoking `codex_handoff.py`, write the approved style anchor, verbatim dialogue, shot ledger (if user-supplied), treatment, and asset registry into `<project_dir>/00-project.md`. Never pass creative intent only as an ad-hoc summary.
2. **Strict session isolation.** `compile` and `review` always run as separate `--ephemeral` `codex exec` invocations. Never let the same Codex session both write a spec and review it.
3. **Single writer at a time.** Wait for `codex exec` to finish before editing project files from the host.
4. **Right granularity.** Use `g40.py set` directly on the host for single-field tweaks (`force.view`, `dur`, etc.). Use `codex_handoff.py` for whole-clip spec builds, structural refactors, or independent cross-model reviews.

## Commands

Run from any directory (Python 3 standard library only; `plugin_root` defaults to this plugin's root):

```bash
# Delegate D3 spec writing + g40.py build
python3 -I <plugin_root>/skills/cinedance-codex/scripts/codex_handoff.py \
  compile <project_dir> <clip_id> [--model MODEL] [--sandbox workspace-write] [--dry-run]

# Delegate isolated zero-history D4 independent review (writes <project_dir>/review.md)
python3 -I <plugin_root>/skills/cinedance-codex/scripts/codex_handoff.py \
  review <project_dir> [--clips 1,2] [--fault "描述问题"] [--model MODEL] [--dry-run]
```

Options:
- `--model MODEL`: override the model passed to `codex exec -m` (omit to use your Codex CLI default).
- `--plugin-root DIR`: override auto-detected plugin root.
- `--dry-run`: print `{"cmd": [...], "prompt": "..."}` JSON without calling `codex`.

## Outputs

- `compile`: updates `<project_dir>/<clip_id>.json` (plus `<clip_id>.acting.json` / `bible.json` when needed), runs `g40.py build`, and saves Codex's summary to `<project_dir>/out/<clip_id>.codex-compile.txt`.
- `review`: runs the rubric from `agents/director-reviewer.md` in a fresh session, writes `<project_dir>/review.md`, and saves the verdict line to `<project_dir>/out/codex-review.txt`.
