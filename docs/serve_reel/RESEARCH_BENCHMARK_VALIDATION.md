# Scientific Benchmark Validation in TennisLabAI

The validator in `serve_reel/code/common/research_benchmark.py` builds a versioned Benchmark Validation record from a Comparison, its exact Metric, Baseline definitions, Metric Results, Trials, Dataset Snapshot, Split Manifests and an explicit reference-standard manifest.

## Critical gates

- Exact Metric ID/version and accepted reference type.
- Reference coordinate space and supported quantity match the Metric scope.
- Human-reviewed 2D references declare an explicit keypoint schema and review/adjudication status; 3D references require a calibrated world frame; IMU references require documented sensor placement, calibration, synchronization and supported quantities.
- Split Manifests bind to the exact Dataset Snapshot, leakage checks pass, and the selected partition contains only snapshot records.
- Participant-disjoint claims require participant grouping and zero observed train/test participant overlap.
- Every arm's Baseline must be applicable to each referenced Trial condition.
- Every Metric Result must pin the exact Metric, Baseline, Run, Trial, Snapshot, Split and reference; its sample accounting must reconcile.
- Sparse strata, unassessed reference uncertainty and non-participant-clustered inference remain explicit limitations.

## Decision behavior

Critical failures block benchmark interpretation. Missing critical evidence remains pending/not assessed; it is never promoted to pass. Major/minor warnings yield a qualified result. The validator does not infer that a candidate model is superior, does not assess practical significance, and does not approve dataset release.

The schema is pinned in CI through `TENNISLABAI_PROTOCOL_ROOT`. The current test fixture is synthetic and validates contract behavior only; it is not an empirical benchmark.


## Human 2D reference qualification gate

A human-annotated 2D reference must link to a `reference_standard_qualification` artifact whose status is `qualified` or `qualified_with_limitations`. The validator checks exact reference ID/version, source Dataset Snapshot, keypoint schema and supported keypoint scope. Missing or incomplete qualification is `not_assessed` and keeps the benchmark pending; a rejected or mismatched qualification fails the critical gate. A limited qualification is retained as a warning with its limitations. The validator does not recompute inter-annotator agreement from raw annotations and does not independently certify the empirical quality of the reference.
