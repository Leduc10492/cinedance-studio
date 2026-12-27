# Capabilities and Project State

## Runtime contracts

Use the available Higgsfield model discovery and constraint operations to verify the requested model, video-reference mode, duration, aspect ratio, resolution, audio behavior, and supported media roles. Respect the user's model choice separately for image preparation and video generation. An image model is not a video backend. Do not assume a reference image supplies a reproduced motion interval.

The current batch operation accepts one to six indexed video requests, each creating one job on successful submission. The current wait operation accepts up to eight indexed jobs and returns statuses and result URLs. The exact-jobs gallery accepts up to twenty-four jobs. Verify current limits at execution and retain the exact callable identifiers returned by discovery; these operation descriptions are not function names.

Frame extraction, probing, matching, rendering, and audio processing need a media execution environment. The Higgsfield cloud sandbox provides FFmpeg and FFprobe, but is separate from the user's local filesystem and its files are temporary. Bring authorized media into the environment using returned media URLs. For sandbox-generated outputs, reserve the upload destination first, create and upload the bytes within the same producing operation, and confirm only after a successful upload. Preserve exported artifacts before the sandbox expires. Use the supported background execution and status contract for longer work. Discover additional matching libraries or an existing calibrated compositor before promising measured assembly; their availability is not implied by FFmpeg alone.

Use the attachment upload operation only for supported user attachments, not arbitrary local or sandbox paths. For local-only files, resolve an available supported transfer route before generation. Never pass a machine path as a media UUID. Keep upload credentials and signed transfer URLs out of exported project notes.

## Assets

Inspect each supplied reference. Use character sheets (for example from `cinedance-character`) to anchor identity and wardrobe, and only the location references (for example cards from `cinedance-location`) still authorized for the current section. Sheets and cards stay image references; the start image of a continuation is a frame of the accepted predecessor (continuation generation). A request to omit a location asset leaves the generated predecessor as the spatial reference. Do not reattach a rejected environment to repair geometry.

When requested, edit a character sheet with the chosen image model, inspect the result for identity preservation and the requested change, then save it as the new project asset. Create a reusable character element if requested and supported by the selected video model; otherwise use its confirmed reference image in a supported role. Discover element injection rules rather than treating an element identifier as an ordinary media identifier. Retain the earlier asset for provenance without continuing to attach it.

## Durable checkpoint

Before submitting or rendering, save a project checkpoint outside the skill package. Record source identifiers, confirmed locations, native durations and frame rates, selected variants, active corrections, asset versions, generation settings, overlap bounds, source-to-timeline mappings, transforms, crop, and the accepted master. Preserve original raw files or durable retrievable identifiers independently of display previews.

Immediately save each submitted job identifier with its stable batch index and prompt. Update terminal status, returned raw result, inspection findings, user selection, and assembly status separately. On resume, reconcile known jobs before submitting replacements. A timeout or partial submission failure does not authorize repeating an entire batch. Unknown outcomes need reconciliation; failed items must remain visible in the record. Never record a job as completed merely because a request was accepted.
