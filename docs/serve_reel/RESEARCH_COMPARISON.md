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
