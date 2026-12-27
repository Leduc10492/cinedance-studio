# Overlap Assembly

## Preserve the source clock

Use the selected raw continuation and its exact predecessor, not compressed previews. Map the continuation's time zero to the predecessor's recorded reference start on the master timeline. Its first four seconds correspond to the predecessor's reference interval. The old tail is replaced after the measured handoff; it is not played again after the overlap. Derive total duration from source placements and retained frame intervals rather than subtracting a fixed overlap from every full clip.

Do not add a time offset merely because it improves a diagnostic match. Compare corresponding action phases on native timestamps first. A regenerated prefix that materially changes timing must be rejected or explicitly treated as a different edit; do not conceal it with speed changes, repeated frames, synthetic interpolation, or a long dissolve. Inspect duration rounding and any surplus encoded endpoint frame before deciding the intended retained interval.

## Measure the transition

Use an available verified matching implementation to compare corresponding frames across the overlap, estimate a robust spatial alignment, and record support, residual error, and spatial coverage. Background geometry and actor motion must both remain credible. Existing calibrated thresholds belong to their original resolution and metric; record them and never relax them solely to force a pass. A still-frame resemblance alone does not establish a usable moving overlap.

Choose a short transition inside the best supported interval; approximately one second is an overridable default. Inspect adjacent frames and real-time playback for ghosting, scale changes, camera jumps, and action repetition. If a match is unusable, preserve the selected source and previous master, report the defect, and use any remaining authorized regeneration scope. A plain concatenate or arbitrary dissolve is not a verified seamless join.

## Render once from the accepted chain

Retain each source-to-timeline placement and compose its spatial transform into the common output coordinate system before resampling. Apply the composed transform once per raw source. If measured alignment varies during the overlap, use only the supported correction there and hold its last verified value after that interval; do not extrapolate camera drift or animate a return to identity. Compute a consistent valid viewport across retained sources, preserve the agreed aspect ratio, and report additional crop. Do not add unstable zooms or black borders to hide poor alignment. A crop that removes required story content fails the framing check.

Use complementary blend weights that sum to one during the transition, with a single source outside it. Keep a consistent output time base derived from the accepted sources. If frame rates differ, resolve the timing strategy explicitly instead of silently duplicating or discarding motion. Preserve prior accepted handoffs when adding a continuation.

Align audio to the same source placements and blend corresponding tracks over the same handoff. Preserve intended gain and continuity; normalize sample format only as required for rendering. Do not pad the ending, hold a final frame, or double the overlap audio to reach an estimated duration.

Write a new candidate master and a short transition preview. Retain the previous accepted master until decoded frame count, timing, audio duration, joins, and actual ending have been checked. Save measurements and the final source mapping with the project checkpoint. If the required matching or composition capability is unavailable, explain that assembly remains incomplete rather than labeling a rough cut as verified.
