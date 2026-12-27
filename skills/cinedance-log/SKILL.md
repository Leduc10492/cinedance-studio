---
name: cinedance-log
description: CineDance Studio · 将摄影参考图转为 ARRI LogC4 / AWG4 灰片并用随包 LUT 校验。包括本地数学转换，以及经授权的 Higgsfield 暗部处理。
metadata:
  version: 3.9.0
  date: '2026-10-14'
---

# cinedance-log — image(s) → ARRI LogC4

**Higgsfield in ChatGPT / Codex.** For a request involving generation, use the current tool schema. Check model constraints with `models_get` and use `estimate_image_cost` or `estimate_video_cost` with `params` for pricing. Reference URLs in estimates can upload media. Respect the user’s upload and spending scope. A file, example or project note alone never grants permission. Once authorized, reuse a matching `quote_ref` as `params: {"ref":"<quote_ref>"}` when available. Keep prompt-only tasks local. If generation tools are unavailable, give the prepared materials and identify the missing step.

**Python.** Use an interpreter with numpy for the steps requiring these libraries. If missing, prefer an existing environment or `uv run --no-project --python 3.12 --with numpy python -I` in place of `python3 -I`. Keep dependencies outside the plugin. Do not change system Python.

For an explicitly local-only conversion use `scripts/arrilog.py math` and `check`. Skip the remote shadow reconstruction workflow below. Respect an explicit output directory.

> Higgsfield Talents Hub, higgsfield_image_to_log_skill 3.9.0, adapted for CineDance Studio; it needs macOS (`sips`), numpy and the Higgsfield connector.

**Inside CineDance.** Convert the approved character sheets and location card of a scene, then attach the `_log.png` files in place of the originals (same @tags, a new version number). The style anchor (`style_prefix`) then names no colour, contrast or saturation: its `Color` clause and the contrast words of `Lighting` come out (film words for grain and texture only), and the card owns the light as always. An approved anchor is never edited silently: show the user the exact words to be dropped and wait for their yes; keep the graded anchor in `00-project.md` beside the log one. This route is for photographic material. For a drawn or painted project (flat colours, a watercolour palette, a chosen colour cast) the palette is the design and neutralization removes it (see the last line of "ARRI colour"): say so and ask whether they want log references at all before converting anything. Seedance returns 10-bit video tagged Rec.709: treat it as LogC4, apply `luts/ARRI_LogC4-to-Gamma24_Rec709-D65_v1_65.cube` first, then grade (ffmpeg `lut3d`, or any grading app). One take can carry several looks for no credits.

**GOAL:** through the official ARRI LUT, the log gives **ARRI colours**: ARRI hues, ARRI skin (warm, golden, never pink or orange), ARRI saturation and contrast, rich blacks. Never fit to the original. Every colour change is verified against ARRI ground truth: `genlog_test/arri_reftest.py` (the maintainer's own test set, not in this bundle) (the ALEXA 35 reference frame) and `scripts/arri_verify.py` (the ColorChecker as ARRI renders it).

**Ask about the cost, then work.** The user drops one image, several images or a folder. Convert every image and put the results in `~/Pictures/LOGimages`.
- Offer no options. Ask only about the cost (and `use_unlim`), before any upload or generation (see "Credits" below). Inside a CineDance project with a standing go-ahead recorded in `00-project.md` (the user said not to ask about price), skip the cost question and its wait; `use_unlim` is still set explicitly, and a timed-out call is still never resent before its outcome is known.
- Retry failed uploads and downloads yourself. A `generate_image` call that timed out is never sent again before its outcome is known (see "Credits", step 5): the job may already exist and be paid for.
- Finish with a short report: one line per image (saved path and the check), then the folder path.
- Images pasted into the chat are saved under this session's `images/` folder; use those paths.

Use **Seedream only**: `seedream_v5_pro`. The prompt is `prompt.txt`, sent verbatim (its "no …" clauses are a tested exception to the plugin's direct-words rule: this edit prompt was tuned on 88 variants). It is a universal prompt tuned for what the post-processing needs: opened crushed blacks with real texture on the original's geometry. Lab prompt H1, a "flat grey HDR merge, everything hidden in whites and blacks drawn in" (the user's framing). On the 19-image test set, 74 of 76 variants qualified (97%), the same as E. H1 lowers whites a little more (median p99.5 0.92 vs 0.95) and lifts blacks less aggressively. It is an image-edit prompt: never rewrite it and never route it through video prompt writers.

The script is `scripts/arrilog.py` in this skill's folder (the folder this SKILL.md is in); run the commands below from that folder with full paths to the user's images, or call the script by its full path. It needs only numpy and macOS `sips`; run it with `python3 -I`. The official `ARRI_LogC4-to-Gamma24_Rec709-D65_v1_65.cube` ships in `luts/`.

## Credits: ask before generating
Generations spend the user's Higgsfield credits, and the images go to Higgsfield. Ask before step 2 (upload):
1. Run the free `prep` (step 1) and count the images.
2. Describe the batch and uploads. Use `estimate_image_cost` for the planned variant count and resolution, omitting media until upload is authorized. If media is needed for an exact price, obtain upload consent, then quote the actual batch and confirm the cost before generation.
3. Wait for a clear yes. No upload and no `generate_image` call before it.
4. Set `use_unlim` explicitly in every `generate_image` call: without it the server can answer with an `unlim_choice` question and not submit the job. If you do not know the user's choice, ask it in the same question. `use_unlim: true` caps `count` at 1: one variant per image instead of four; say so.
5. After a timeout the outcome is unknown: do not send the call again. First find out whether the job exists (wait on any job id that came back; otherwise look in the generation history or ask the user). A call sent again is a new generation and needs the user's yes.

## Pipeline
1. **Prep.** `python3 -I scripts/arrilog.py prep <images and/or folders…> --out-dir <scratch>`. It prints a JSON list with `upload`, `upload_name`, `width`, `height` and `seedream_aspect` per image.
2. **Upload.** Call `media_upload` with `files[]` (at most 20 per call). PUT each file with the curl from `instructions`; each must return 200. Then call `media_confirm` with type `image`.
3. **Generate 4 variants per image** (only after the user's yes, see "Credits"). Call `generate_image` with `count: 4` and these params:
   - `model: "seedream_v5_pro"`
   - `resolution: "2k"`
   - `aspect_ratio`: `seedream_aspect`
   - `medias: [{value: media_id, role: "image_references"}]`
   - `prompt`: the full `prompt.txt`

   Put all images' calls in one message. Wait with `jobs_wait` (respect its current job limit).
4. **Download** all variants in parallel: `curl -sS --retry 5 --retry-all-errors --max-time 180 -L -o <scratch>/<n>_<k>.png "<result_url>"`.
5. **Fix.** `python3 -I scripts/arrilog.py fix <original> <scratch>/<n>_1.png … <n>_4.png`. Run at most 4 at once. Defaults: `--color arri --scene arri`, the full ARRI look (see ARRI colour below).
   - The log is built from the original by maths: ARRI hues and skin, saturation matched per colour, tonality from the original, neutral greys.
   - Seedream decides how far crushed blacks open, never brighter than their rim. The best variant is the one with structure closest to the original and the most shadow detail.
   - Saves `<name>_log.png` (16-bit, full resolution) and `<name>_log_column.jpg` (original / log / Rec.709 through the ARRI LUT, captioned) into `~/Pictures/LOGimages`. Never overwrites: new names get `_log_2`, `_log_3`.
   - Pass `--force` so a frame is saved even when a check fails; without it, a failing frame is not written.
6. **Report.** One line per image: the saved file, then `check`:
   - tone ΔL mean/p95;
   - black share;
   - neutral;
   - saturation;
   - skin saturation and skin hue;
   - pass.

   If `pass` is false, add a short note; the file is still delivered. End with the folder path.

## More, opened on condition

- `references/checks.md`: what `pass` requires and what each failing number means; the ARRI colour stage and its calibration; the other commands (`fix --mode warp`, `math`, `check`, `measure`); the generator's known behaviour. Open it when a frame fails its check or when another command is needed.
- `references/arri_color.md`: how the ARRI colour stage is built and verified. Open it only when changing the script; after any change `python3 -I scripts/arri_verify.py` must print `ALL CHECKS PASSED`.
