# Checks, ARRI colour, other commands, known behaviour

Opened from `SKILL.md` when a frame fails its check, when another command than `fix` is needed, or when the script is being changed.

## Check meaning (`check_arri`, ARRI mode)
`pass` needs all of these:
- tone mean ΔL ≤ 3 and p95 ≤ 8, measured through the ARRI LUT against the original's lightness;
- clipped ≤ 0.3%;
- black (L\* < 4) ≤ 3%;
- neutral ≤ 3: near-grey cast against the neutralized original, per lightness band;
- saturation within ±7% overall and on skin;
- skin hue within ±6° when `--skin-hue arri`, ±3° when `--skin-hue original`.

These are the limits of `--scene display`. In the default `--scene arri` the script checks more loosely, because moving away from the original is the intent: saturation and skin saturation ±100%, skin hue ±30°, tone not checked, black counted below L\* 2 (`--scene camera`: saturation ±100%, skin hue ±15°). Report the numbers as they are.

A warm interior whose pale-warm walls look like skin can sit at neutral 3–3.5, because cast removal never touches skin tones.

## ARRI colour (default `--color arri --scene arri`): full ARRI look
Nothing is matched to the original. The original is read as a standard Rec.709 camera picture:
- the BT.709 camera curve is undone per channel, and its highlight knee is undone too (the original's white becomes 2 stops of highlight);
- middle grey lands at 18%, as on an ALEXA;
- then Rec.709 → ARRI Wide Gamut 4 → LogC4.

**ARRI skin (v3.9):** skin tones are pulled 80% toward ARRI's measured skin locus. That is the chroma and hue of real skin through the official LUT at each lightness, measured on the ALEXA 35 reference frame with fair and dark skin over −1…+2.5 stops (`references/arri_skin_curve.json`). AI images carry paler skin than an ALEXA sensor records, so without this the LUT renders it grey-pale. Other colours stay pure ARRI rendering.

**Calibrated on ARRI's own ALEXA 35 reference frame** (Helen & John: the true LogC4 TIFF plus its Rec.709, downloaded from arri.com/samplefootage; the test is `genlog_test/arri_reftest.py` (the maintainer's own test set, not in this bundle)). An AWG4 exposure / saturation / hue trim (×1.005, ×1.276, −1.14°) makes ALEXA material round-trip: through the LUT, saturation 0.99, hue +0.6°, skin 1.01 / +1.1°, ΔE 4.4 → 3.1, luma bias −1.3/1023. Our LUT application matches ARRI's own Rec.709 render to ΔE 0.12.

The official ARRI LUT then applies everything itself: ARRI's S-curve (contrast, toe, highlight roll-off — white ends near 0.91, never clipped), ARRI saturation, hues and skin. A tiny flare keeps the darkest black at 0.035 instead of zero.

- **Crushed blacks:** all of Seedream's opened-shadow detail is laid into a band just above the floor of the mode. The band's height is capped by the crushed area's own rim, so a vignette or an empty corner never comes out lighter than its surroundings, in the log or through the LUT.
- **Neutralization** removes casts from greys only, never from skin.
- **Options:**
  - `--scene display`: ARRI hues with the original's saturation and tonality;
  - `--scene camera`: older scene estimate;
  - `--color original`: exact inverse LUT.

After any change, run `python3 -I scripts/arri_verify.py`; it must print `ALL CHECKS PASSED`.

## Other commands
- `fix --mode warp`: the generator's own pixels through a global curve + chroma warp. The default, `--mode original`, builds the log from the original (Pipeline step 5), with generator detail only in crushed blacks.
- `math <original>`: inverse LUT only, no generation.
- `check <log> <original>`: put any LogC4 image back through the LUT and check it.
- `measure <image>`: report black, grey, white and chroma.

## Known behaviour (tests 2026-10-14, 88 Seedream variants)
- On its own, Seedream returns a strict log only 23–27% of the time:
  - it ignores numeric targets;
  - it brightens dark scenes;
  - it sometimes leaves portraits unlifted.
- Reliability comes from four variants plus the code grade.
- Strongly coloured scenes, such as an all-red room, lose their colour cast to neutralization by design.
