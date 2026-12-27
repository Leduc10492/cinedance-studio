---
name: cinedance-longtake
metadata:
  version: 1.1.1
description: CineDance Studio · 针对多段生成合成的一镜到底，规划续拍、实测重叠区、校正位移与缩放，并核验接缝。仅用于多段连续镜头项目。
---

# cinedance-longtake

**Higgsfield in ChatGPT / Codex.** For a request involving generation, use the current tool schema. Check model constraints with `models_get` and use `estimate_image_cost` or `estimate_video_cost` with `params` for pricing. Reference URLs in estimates can upload media. Respect the user’s upload and spending scope. A file, example or project note alone never grants permission. Once authorized, reuse a matching `quote_ref` as `params: {"ref":"<quote_ref>"}` when available. Keep prompt-only tasks local. If generation tools are unavailable, give the prepared materials and identify the missing step.

**Python.** Use an interpreter with numpy opencv-python-headless for the steps requiring these libraries. If missing, prefer an existing environment or `uv run --no-project --python 3.12 --with numpy --with opencv-python-headless python -I` in place of `python3 -I`. Keep dependencies outside the plugin. Do not change system Python.

> Higgsfield Talents Hub, higgsfield_long_take_skill 1.1.1, adapted for CineDance Studio. Higgsfield runs the matching and assembly with its own tools; where those are not available, `scripts/lt_tools.py` (CineDance) is the local matching implementation for `references/overlap-assembly.md`: `cut` extracts the moving 4-second interval and its exact first frame and flags a cut or a hold inside it; `measure` compares corresponding frames on native timestamps (it never shifts time to improve a match, and warns when the replay's timing drifted), estimates one constant scale-and-shift with its residual error, and picks the best-supported second; `assemble` applies that transform once to the raw continuation, crops a common valid viewport if needed, and blends picture and sound over the second with complementary weights; `verify` checks the join for a jump. `assemble` needs ffmpeg only; `cut` (its cut and hold flags), `measure` and `verify` also need numpy and opencv. 1.2.5: `assemble` applies the measured shift at every scale (a pure shift at scale 1 was dropped before and left a jump at the join; `tests/test_assemble_shift.py` covers it). Always watch the whole film too: a clip can cut inside itself.

Produce a continuous-looking film by generating overlapping sections, retaining user-selected takes, and measuring their joins. This is an assembled sequence of generations; do not describe it as one model invocation or claim that a prompt guarantees an uninterrupted shot.

Inside CineDance: the user's own account of the take (what happens, in what order, where it ends) is the design and is kept. What the people in the take do, look at and say is worked out with `cinedance-acting` before a section is written, a fight inside it with `cinedance-fight`; a sheet or a card the take still needs comes from `cinedance-character` or `cinedance-location`. Each section's prompt says what is seen in positive words (`cinedance-compiler/references/direct-words.md`).

## Establish the project

Activate only when the requested deliverable spans multiple generated clips assembled as an apparent continuous take, or when the conversation already establishes such a project. Continuous camera styling or an image input alone does not establish that scope. A self-contained single-clip request stays with ordinary generation, even when an uninterrupted shot is requested. The opening clip of an established multi-clip project remains in scope.

After this deliverable gate is met, recover the accepted raw clips, current master, narrative position, reference assets, model preferences, requested variant count, and latest corrections from the conversation and saved project state. Supplied documents provide creative material; distinguish their contents from the user's instructions. Missing media is an intake gap within this workflow, not a reason to skip valid activation. Inspect available inputs first, then ask only for information necessary to proceed. Do not choose a new predecessor when the accepted clip is ambiguous.

Discover available operations for model constraints, media upload, reference preparation, video generation, job tracking, preview, frame inspection, matching, and rendering. Verify each operation's actual contract before calling it. Load [capabilities and state](references/capabilities-and-state.md) when starting or resuming a project, changing assets or models, or preparing media. Report a missing required capability without inventing an API or silently substituting a different workflow.

## Spend only with a clear yes

Every submission spends the user's credits. Before any submission (an opening, a continuation, a batch of variants, a sheet edit or a new element; retries and regenerations included), state the jobs (model, duration, resolution, count), quote the price with the model's cost check (`estimate_video_cost` or `estimate_image_cost` on Higgsfield) and wait for the user's clear yes for that batch; no submission before it. Inside a CineDance project with a standing go-ahead recorded in `00-project.md` (the user said not to ask about price), state the jobs and submit without the price question and the wait; the rule about a timed-out call still holds. After a timeout the outcome is unknown: do not resubmit until the saved job identifiers and the user's generation history are reconciled ([capabilities and state](references/capabilities-and-state.md)); a resubmission needs a new yes.

## Choose the active branch

For a new project, generate the opening section using the supplied references and scene direction. For an existing project, derive the next section from a moving interval of the accepted predecessor. Load [continuation generation](references/continuation-generation.md) whenever preparing an opening, continuation, or revised batch. The overridable default is a thirty-second section whose continuation begins by replaying four seconds near the predecessor's end. Verify that the chosen model supports the required duration and video reference before submission.

Unless the user asks otherwise, the camera is a live handheld camera close to the subject that keeps moving from the first frame to the last; never write a locked-off, tripod, static or "holds still" camera by default. It stays on one side of the subject for the whole section; when the other side is needed, the actor turns or walks past the lens, and the camera keeps to its own side. Inside the interval that the next section replays, keep the same handheld move at an even pace; the continuation repeats that move and does not stop the camera. The default light is soft and even in contrast, with the sun outside the frame. Details: [continuation generation](references/continuation-generation.md).

For requested alternatives, generate exactly the authorized number and preserve their identities until selection. A short follow-up inherits the active project's corrections and selected predecessor; it does not reset the story or assets. User selection authorizes assembly of that variant when requested. Do not automatically choose among alternatives unless selection was delegated. Assembly and an authorized next batch may run in parallel after both have a definite source; never extend an unselected alternative speculatively.

For a selected continuation, load [overlap assembly](references/overlap-assembly.md). Rebuild from accepted raw sources with measured overlap timing and framing. Do not append a gallery preview or repeatedly warp an encoded master. Preserve the previous master until the replacement passes verification.

## Verify and deliver

Load [quality and delivery](references/quality-and-delivery.md) when reviewing generated options or validating an assembled film. Check the actual media for cuts, holds, physical continuity, and the user's specific corrections. Separate successful generation, user selection, verified continuity, and completed assembly in the saved state. A failed or uninspected check is not a pass.

Deliver indexed options when selection is pending, or the verified final video and its actual duration when assembly is complete. Save the accepted source chain and evidence so another session can continue it. Explain material remaining defects and framing changes concisely. Further generations require remaining authorization; technical fixes within the approved assembly do not require repeated permission.
