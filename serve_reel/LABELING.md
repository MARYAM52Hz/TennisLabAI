# CVAT labelling guide for TennisLabAI

This guide distinguishes the **current research annotation template** from the **legacy serve-reel analysis pipeline**. They are related, but they do not consume every label in the same way.

## Export and template version

Export CVAT tasks as **CVAT for video 1.1**. Preserve the original video and the exported XML/ZIP together.

The checked-in 33-point Protocol repository template is documented in:
- `TennisLabAI-Annotation-Protocol/cvat/project/labels.json`
- `TennisLabAI-Annotation-Protocol/docs/cvat_mapping.md`

Checked-in repository-template inventory (not the user's current operational Web UI profile):
| Label | CVAT type | Current structure / purpose |
|---|---|---|
| `P_player_skeleton` | skeleton | 33 keypoints: 18 body/foot/spine points, 11 face points, and 4 hand points (repository template only) |
| `R_racket_skeleton` | skeleton | 10 racket landmarks |
| `R_racket_face` | ellipse | Racket/string-bed face geometry |
| `B_ball` | ellipse | Ball extent on visible frames; multiple tracks may exist |
| `B_ball_center` | points | Explicit ball-centre observations, when annotated |
| `B_contact_racket` | points | Contact evidence point, associated with the ball at first racket-ball contact |
| `B_contact_ground` | points | Ball-ground contact/bounce observations |
| `C_structured_court` | skeleton | 20 named court landmarks: 16 court-line landmarks and 4 net-region landmarks |
| `M_player_info` | tag | Player-level metadata, when known |
| `E_serve_stage` | tag | Frame-level stage labels; they are not interval boundaries by themselves |

### Temporal tag semantics

CVAT video tags annotate individual frames; unlike shape labels, tags are not trackable across frames. See the [CVAT vocabulary documentation](https://docs.cvat.ai/docs/manual/basics/vocabulary/) and [video annotation format](https://docs.cvat.ai/docs/manual/advanced/formats/format-cvat/).

Therefore, the seven values on `E_serve_stage` (start, release, loading, cocking, acceleration, deceleration, finish) identify a stage at a particular frame. The current tag does not encode both the start and end of a phase interval. Do not convert a single stage tag directly into a duration-bearing canonical phase, or infer interval boundaries from first/last occurrence without an explicit policy.

The loss-aware parser now preserves root-level frame tags, including frame, label, source, group and attributes. Until a reviewed mapping policy exists, the canonical exporter rejects records containing frame tags rather than silently dropping them or fabricating phase intervals. The canonical phase schema still requires explicit start and end timestamps.

### Important: legacy exports are not all the same version

The checked-in example exports in `serve_reel/examples/` include a **22-point player skeleton** (18 body/foot/spine points plus 4 hand points). This ordered 22-point structure is also the user's currently confirmed operational CVAT Web UI profile, preserved as `cvat/project/labels.webui.operational.22.v1.json` in the Protocol repository. The Protocol repository separately retains a 33-point repository template with 11 additional facial points.

Do not silently treat 22-point and 33-point annotations as identical. Preserve the exact source profile/version and configuration fingerprint with each task/export. Missing face landmarks in a 22-point export mean “not part of that profile”, not “occluded” and not “outside”.

## Annotation rules

1. **One record/clip should represent one serve attempt.** Keep the original video, CVAT task/export, view, camera mode, and annotation-template version traceable.
2. **Player keypoints:** use anatomical left/right (the player's left/right), not image left/right. Use the same anatomical definitions across side and back views.
3. **Visible vs occluded vs outside:** place visible points on observed image evidence. For an occluded joint, provide a location only when it can be estimated defensibly from adjacent frames/anatomy, and retain CVAT's occluded flag. If its location cannot be estimated reliably, leave it unannotated and flag it for review; do not fabricate a coordinate. Use outside only when the point/object is genuinely outside the image. A point absent because the template does not contain it is not outside.
4. **Temporal coverage:** annotate the full analysis window. Use keyframes and interpolation where appropriate, but inspect the interpolated track through the motion. Increase temporal density around toss release, racket drop, acceleration, contact, and early follow-through. Do not assume a fixed frame rate when interpreting time.
5. **Racket:** keep the 10 landmark definitions consistent. The face ellipse is a separate geometric observation; do not substitute it for the racket skeleton.
6. **Ball:** annotate the ellipse on visible frames. Use `B_ball_center` when an explicit centre is available/required by the task. Keep distinct ball tracks distinct and identify the serve ball explicitly during review; do not rely solely on an automatic nearest-track heuristic.
7. **Racket-ball contact:** place `B_contact_racket` on the ball at the best-supported first-contact frame. This is a point-timed event, not a phase interval. If the exact frame is ambiguous, set `frame_exact=false` where that attribute is available and flag the clip for review. Do not claim frame exactness merely because CVAT requires a selected frame.
8. **Ground contact:** annotate each visible ball-ground contact relevant to the serve. Identify the first post-contact bounce separately during review.
9. **Court geometry:** the current template has 20 landmarks. For a fixed back-view camera, frame 0 may be used for the legacy calibration workflow only when the court/camera are static and the landmarks are sufficiently visible. For a moving camera, one frame is not a valid complete calibration record: annotate court evidence at multiple representative frames/states and retain the frame/time association. Do not treat geometrically inferred points as directly observed points.
10. **Metadata:** fill player ID, dominant hand, skill level/WTN, grip, spin, serve type, bounce type, and impact speed only when supported by supplied information or defensible observation. Never accept a default value as evidence. Use an explicit unknown/unspecified convention in the project protocol when the information is unavailable.
11. **Quality review:** review left/right consistency, track identity, keypoint visibility, racket-ball association, contact timing, court-point identity, and temporal interpolation before marking an annotation complete.

## What the legacy analysis kit currently consumes

The legacy `serve_reel` pipeline was developed and tested against particular fixed-camera examples and older annotation exports. Its current requirements and limitations are documented in `INPUT_STANDARDS_AND_CALIBRATION.md` and `docs/serve_reel/CANONICAL_INTEGRATION.md`.

In particular:
- Its checked-in examples use 22 player keypoints, not the full 33-point template.
- Its back-view calibration path uses the 20 court landmarks in frame 0 and assumes a static camera.
- The parser can preserve additional CVAT keypoints and metadata, but preservation does not mean every downstream analysis module uses them.
- Moving-camera footage, per-frame court calibration, Side/Back synchronization, and IMU ingestion are not yet fully implemented in the legacy analysis path.
- `M_player_info`, `E_serve_stage`, and `B_ball_center` are valuable research annotations even where a legacy analysis function does not currently consume them.

Do not discard useful annotations merely because the legacy pipeline does not yet use them. Keep the CVAT export as the source annotation record and treat `labels.pkl` as a derived legacy representation.
