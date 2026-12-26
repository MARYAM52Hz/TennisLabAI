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
- Root-level frame tags are preserved with their frame index, label, source, group and child attributes, including the proposed v1.2 phase-boundary labels.

The preparation path also transforms ball-centre points with the legacy image transform and rejects multiple player or racket tracks until the downstream biomechanics path supports explicit participant and equipment association.

## Canonical exporter now implemented in this branch

The new `serve_reel/code/common/canonical_export.py` module converts loss-aware parser output into canonical observations and events without changing the legacy `labels.pkl` contract.

- The caller must supply a complete record context, target video stream ID, one presentation timestamp per decoded video frame, and original image dimensions. The parser now preserves `total_frames`; the adapter checks timestamp-array length against that declared decoded-frame count rather than estimating video length from the last sparse object annotation. It rejects missing stream metadata, invalid dimensions, non-monotonic timestamps, and frame references without timestamps.
- Player and racket keypoints, temporal court keypoints, ball ellipses, racket-face ellipses, ball-centre points, and contact points become separate observations.
- Every observation retains the original CVAT label, shape family, track attributes, and per-shape attributes in optional `source_metadata`.
- Player-skeleton observations additionally carry `source_metadata.annotation_profile_id`. The caller must pass this ID explicitly, and it must resolve to exactly one immutable entry in the record's `annotation_profiles` registry; the exporter never guesses a profile from point count or landmark names.
- Each profile entry declares `point_count` and an ordered, unique `keypoint_names` list copied from the exact CVAT skeleton configuration. The exporter rejects unknown keypoint names, malformed profile definitions, and per-frame point order that conflicts with the registered order. Sparse frames remain valid: absent points are not synthesized and are not treated as profile mismatches.
- Player-skeleton export now requires a versioned `cvat_import_manifest`, not a caller-supplied bare profile fingerprint. The manifest binds the CVAT Project/Task IDs, XML export SHA-256, retrieved task-configuration SHA-256, registered profile ID/version/config Git-blob SHA-1, source-media identity and importer source commit. The exporter checks manifest structure, checksums, profile ID/version/fingerprint linkage and rejects `task_config_match=unverified`. Profile identity and point inventory are selected from the record's explicit registry entry and matching import manifest; the exporter does not hard-code a point count. The currently confirmed operational profile is `tennislabai_cvat_player_22_operational_v1` (22 ordered points, no face landmarks). The separate 33-point `tennislabai_cvat_player_33_repository_v1` remains a checked-in repository template. Either profile can be exported only when its exact registered configuration fingerprint and task-match evidence are supplied.
- Missing/not-annotated keypoints are omitted rather than emitted as fabricated (0, 0) coordinates; a real visible point at (0, 0) is retained.
- Imported observations default to `source.kind=imported` and `review_status=unreviewed`. CVAT XML does not establish annotator identity or human approval.
- A visible `B_contact_racket` or `B_contact_ground` point creates the corresponding event with an evidence-observation reference. Non-visible contact points remain observations but do not create a confirmed event. For `B_contact_racket`, a known CVAT `player_id` must match a player skeleton track and resolve through the caller's explicit `participant_id_by_track` mapping; the event then stores that canonical `participant_id`. An untouched/unknown selector remains unassigned rather than being inferred. Ball-ground events do not claim a participant actor.
- Explicit participant mapping can be supplied by the caller; the adapter does not infer participant identity from a default-looking CVAT attribute.
- Explicit, non-`unknown` `B_contact_racket.stroke_type` values map to canonical `serve_context.serve_type` (`serve_flat` → `flat`, `serve_kick` → `kick`, `serve_slice` → `slice`); `spin` maps when it matches the Protocol vocabulary. Since CVAT XML cannot distinguish an untouched default from an explicit `unknown` selection, neutral `unknown` defaults are treated as absent context rather than overwriting caller-supplied values. Raw attributes remain in `source_metadata`, and conflicting known values are rejected.
- Paired `E_serve_phase_start` / `E_serve_phase_end` tags map to canonical half-open phase intervals using supplied presentation timestamps. Both tags must match on `phase_type` and `player_id`. `player_id=unknown` is rejected; a known local player ID must match a `P_player_skeleton` track and resolve through the caller's explicit `participant_id_by_track` mapping. The canonical phase stores that mapped `participant_id`. Incomplete, duplicate, zero-duration, out-of-window, overlapping, out-of-order, unmapped, or conflicting pairs are rejected.
- Legacy `E_serve_stage` tags remain preserved for historical review but are rejected as a direct interval source. Unknown frame-tag labels are rejected rather than silently discarded.

The parser now also preserves all `B_ball_center` tracks and contact-track records, and retains per-frame court tracks while keeping the legacy frame-0 `court` view unchanged.

## Compatibility boundary

The parser is not yet a full Canonical Research Record exporter. The following remain legacy or incomplete:

| Area | Current behavior | Required next step |
|---|---|---|
| Player pose | Legacy 18-joint analysis subset; parser preserves extra CVAT points | Explicit COCO-17 and biomechanics projections with named mappings |
| Multiple players / rackets | All tracks preserved by parser; preparation rejects more than one player or racket track | Participant/role selection and object association |
| Court | Canonical parser track retains per-frame court points; legacy analysis view remains frame 0 | Court geometry inference, uncertainty and moving-camera calibration |
| Ball | All tracks retained; one contact-associated track feeds legacy pipeline | Explicit object/event relations and ambiguity reporting |
| Timing | Adapter requires caller-supplied frame timestamps; no FPS-based guessing | Wire exact source PTS mapping through side-view unique-frame sampling and quantify timing uncertainty |
| Temporal tags/phases | Proposed v1.2 paired boundary tags map to schema-valid participant-linked intervals; legacy stage tags fail closed | Complete live CVAT v1.2 import/export pilot and review phase-boundary annotation reliability |
| IMU | Not consumed by serve_reel | Separate sensor-stream ingestion and synchronization adapter |
| Canonical JSON | Exporter output validates against the pinned Protocol JSON Schema in CI | Add live CVAT export coverage and retain schema-version compatibility checks |
| QC | Existing reel QC is a pipeline-specific trust report | Keep diagnostic components separate; do not claim a validated composite reliability score |

## Scientific constraints

1. A CVAT annotation is a source observation, not automatically a verified ground-truth measurement.
2. Missing points are represented in the new status maps; zero coordinates must not be used as the sole missing-data test; transforms use visibility masks to preserve valid points at (0,0).
3. The 33-point CVAT skeleton, COCO-17 projection and 18-joint 3D-lift input are distinct representations.
4. Court homography applies only to points on the court plane. Elevated body, racket and ball coordinates require separate reconstruction methods.
5. The Field path must not require IMU. Laboratory sensor streams must retain their own sampling clock, calibration and synchronization uncertainty.
6. A schema-valid JSON record establishes structural conformance, not measurement validity.
7. CVAT video tags are frame-level annotations. Canonical phases are built only from explicit start/end tag pairs; legacy `E_serve_stage` tags do not define interval boundaries.

## Verification

The parser regression suite includes synthetic cases for visibility, track identity, ball-centre extraction, contact association and coordinate transforms, plus an integration test against the 22-keypoint profile. The Protocol repository preserves both the user-confirmed 22-point operational configuration snapshot and a separate 33-point repository template; they are distinct versioned profiles. The current GitHub Actions runs validate parser/exporter behavior, explicit player annotation-profile provenance, phase-boundary failure cases, and complete generated records against the pinned Protocol schema (commit `c2d3c198b21412028637c682c4abee94f1d2be57`). This remains synthetic-fixture validation; no live CVAT v1.2 UI import/export round-trip or annotation-quality study has been performed.


### Profile verification boundary

The parser and exporter cannot recover the CVAT project configuration from skeleton XML alone. Therefore the configuration fingerprint is an explicit importer input, not a value inferred from the number of visible landmarks. Its reliability depends on the importer obtaining the configuration from the actual CVAT task/project used to create the annotations. A partial set of 33-profile landmarks is valid; a historical export must not be relabelled by guessing from that subset.


### CVAT Import Manifest integration

The canonical exporter now requires a `cvat_import_manifest` for player-skeleton tracks. The manifest is a separate immutable provenance artifact defined by the companion Protocol schema. XML export bytes and retrieved task-configuration bytes have independent SHA-256 checksums; the registered CVAT template remains pinned by its existing Git blob SHA-1. The manifest also records CVAT project/task identity, the profile ID/version, the importer build and optional source-media checksum.

The current adapter validates manifest structure and internal linkage. It does **not** yet call the CVAT API, retrieve the real task configuration, calculate the checksums, or independently establish normalized equivalence. The importer must retrieve the actual task configuration and compare its complete relevant label/attribute/skeleton structure, including the exact ordered player keypoints and declared point count for the selected registered profile, before setting `task_config_match` to `exact_content` or `normalized_equivalent`. A manifest marked `unverified` is rejected. The synthetic manifest used by unit tests is not a real CVAT import.


### Deterministic CVAT import builder

The independent module `serve_reel.code.common.cvat_import` now provides `build_cvat_import_manifest`. It accepts byte payloads supplied by a transport adapter, validates that the annotation export is parseable CVAT XML with an `annotations` root, parses the retrieved task-configuration snapshot and registered profile snapshot as JSON, compares those snapshots exactly, verifies the exact Git blob SHA-1 of the registered configuration bytes against the Protocol profile pin, verifies the ordered `P_player_skeleton` sublabels against the selected registered profile's declared `point_count` and `keypoint_names`, and calculates independent SHA-256 checksums for the export, task configuration and optional source media. It also validates project/task/job identities, importer commit identity, timestamp timezone awareness and basename-only export filenames.

This is a deterministic import boundary, not yet a live CVAT API client. The caller must still fetch the actual task configuration and export bytes from the intended CVAT Project/Task, declare the retrieval method (`cvat_api_task`, `cvat_api_project` or `cvat_project_backup`) and optional retained-artifact reference, construct the versioned configuration snapshot, and supply the correct registered profile snapshot. The retrieval-method field is a caller-supplied provenance assertion, not independent proof of remote retrieval. The module does not claim that a caller-provided payload came from a live CVAT server. API authentication, retry/polling for asynchronous export jobs, pagination and remote identity verification remain separate transport-adapter work.


### Operational 22-point profile compatibility

The canonical exporter validates player keypoints against the selected profile registry entry, including its exact point count, ordered names and configuration fingerprint; it does not require 33 points. Regression coverage now includes both the legacy 33-point repository-template fixture and the user-confirmed 22-point operational profile. The deterministic importer builder is likewise profile-driven and must accept either registered profile when the supplied task configuration exactly matches the corresponding pinned snapshot. This does not establish a live CVAT task match: the transport adapter must still retrieve the intended task configuration and supply the correct snapshot bytes before a manifest may claim an exact match.
