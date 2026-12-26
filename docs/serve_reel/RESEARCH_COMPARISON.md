# Research Comparison Execution (EM-02D-02)

## Pairing Engine boundary

The Pairing Engine consumes a validated Comparison plan and sample-level rows loaded from each arm's Metric Observation Set payloads. It pairs each candidate arm against the single declared reference arm using the declared identity fields.

## Deterministic identity matching

- Every identity field must exist and be a non-null scalar.
- Duplicate identity tuples within an arm are rejected.
- The engine never pairs by array position or implicit frame number.
- `strict_identity` requires identical identity sets.
- `common_intersection` permits a declared intersection, while unmatched rows remain counted and reported.
- `fail_comparison` rejects any unmatched identities; `report_unpaired` preserves their counts.

## Observation status and failure accounting

Supported row statuses are `valid`, `excluded`, `not_evaluated`, `inference_failed` and `invalid`. Valid rows require a finite numeric value. Non-valid rows must carry a null value and remain in the paired output with their status and reason. A paired difference is calculated only when both sides are valid; no failure value is fabricated.

The current engine emits matched identities, candidate-minus-reference differences for valid pairs, unmatched counts and per-arm failure/exclusion/not-evaluated/invalid counts. It does not calculate p-values, confidence intervals, effect sizes or multiplicity correction.

## Provenance link validation

`validate_metric_observation_set_link` verifies that a Metric Result and its Observation Set manifest agree on exact artifact reference, Baseline, Metric, Experiment, Run, Trial, Snapshot, Split, sample unit/count/digest and reference standard.

The current functions validate supplied Python objects. Reading Parquet, checking payload checksums, recomputing canonical sample-set digests and database registration remain separate integration tasks.


## Additional cross-artifact validation

`validate_comparison_observation_bundle(...)` checks that every Comparison arm's Metric Result IDs map one-to-one to the declared Observation Set IDs and that the linked artifacts agree on Metric, Baseline, Run, Trial, Snapshot, Split, sample count/digest and reference standard. It also checks the arm's Trial, Run and Baseline pins against each Metric Result.

A successful pairing result means identities were paired under the declared policy; it is not evidence that the metric, reference annotations or model outputs are scientifically valid.


## Comparison Report Builder (EM-02D-04)

`build_comparison_report(...)` creates a versioned report from a computed Comparison and its exact Metric definition. It normalizes stored effect contrasts to candidate-minus-reference before interpreting direction, carries uncertainty and all sample/failure accounting into the report, and preserves overall and stratified rows. It reports adjusted statistical evidence separately from metric-direction reading. Practical significance remains `not_assessed` unless a separately prespecified threshold assessment is supplied. The builder always sets `scientific_approval=not_approved`; human review and release approval are separate.


## Scientific benchmark validation (EM-02D-05)

TennisLabAI's `research_benchmark.py` checks the scientific suitability of a comparison across its exact Metric, Baselines, Metric Results, Trials, Dataset Snapshot, Split Manifests and reference-standard manifest. It verifies reference type/scope and coordinate space, 2D keypoint mapping, participant leakage, Trial-specific baseline applicability, exact artifact linkage, sample accounting, uncertainty documentation and stratification coverage. Critical failures block interpretation; sparse strata and missing evidence remain explicit limitations. This is benchmark-readiness validation, not a model-superiority decision or release approval.
