# Canonical record integration status

This document links the implementation repository to the draft contract in [TennisLabAI-Annotation-Protocol](https://github.com/MARYAM52Hz/TennisLabAI-Annotation-Protocol/tree/work/canonical-research-record).

## Implemented in this branch

The CVAT parser now keeps the existing labels.pkl interface while adding loss-aware metadata:

- Per-keypoint visibility arrays: visible, occluded, outside and not_annotated.
- Per-track player and racket collections with CVAT track IDs and attributes.
- All ball tracks, their visibility states, and contact-associated legacy ball selection.
- The separate B_ball_center point stream.
- Face-ellipse and contact visibility metadata.
- Explicit coordinate-space metadata. Per-track source coordinates remain in original-image pixels; legacy arrays record working-image transforms.
- A frame-range guard for malformed CVAT exports.

The preparation path also transforms ball-centre points with the legacy image transform and rejects multiple player or racket tracks until the downstream biomechanics path supports explicit participant and equipment association.

## Compatibility boundary

The parser is not yet a full Canonical Research Record exporter. The following remain legacy or incomplete:

| Area | Current behavior | Required next step |
|---|---|---|
| Player pose | Legacy 18-joint analysis subset; parser preserves extra CVAT points | Explicit COCO-17 and biomechanics projections with named mappings |
| Multiple players / rackets | All tracks preserved by parser; preparation rejects more than one player or racket track | Participant/role selection and object association |
| Court | Back-view points read from frame 0 | Temporal court evidence and moving-camera calibration |
| Ball | All tracks retained; one contact-associated track feeds legacy pipeline | Explicit object/event relations and ambiguity reporting |
| Timing | Back uses container PTS; side uses a 30 Hz unique-frame time base | Preserve source PTS mapping through unique-frame sampling and quantify timing uncertainty |
| IMU | Not consumed by serve_reel | Separate sensor-stream ingestion and synchronization adapter |
| Canonical JSON | No direct CVAT-to-canonical exporter yet | Implement exporter and validate every output against the Protocol JSON Schema |
| QC | Existing reel QC is a pipeline-specific trust report | Keep diagnostic components separate; do not claim a validated composite reliability score |

## Scientific constraints

1. A CVAT annotation is a source observation, not automatically a verified ground-truth measurement.
2. Missing points are represented in the new status maps; zero coordinates must not be used as the sole missing-data test; transforms use visibility masks to preserve valid points at (0,0).
3. The 33-point CVAT skeleton, COCO-17 projection and 18-joint 3D-lift input are distinct representations.
4. Court homography applies only to points on the court plane. Elevated body, racket and ball coordinates require separate reconstruction methods.
5. The Field path must not require IMU. Laboratory sensor streams must retain their own sampling clock, calibration and synchronization uncertainty.
6. A schema-valid JSON record establishes structural conformance, not measurement validity.

## Verification

The parser regression suite includes synthetic cases for visibility, track identity, ball-centre extraction, contact association and coordinate transforms, plus an integration test against the checked-in 22-keypoint CVAT export. The Protocol repository's current CVAT template has 33 player points; these are not the same taxonomy version. The GitHub Actions run linked to the current branch commit is the authoritative execution record.
