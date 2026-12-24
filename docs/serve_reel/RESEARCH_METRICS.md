# Baseline, Metric and Metric Result Validation

The EM-02 implementation consumes versioned contracts from the companion TennisLabAI Annotation Protocol repository.

## Contract boundaries

- **Baseline** describes a versioned method, including algorithm, model/weights, input and output contracts, preprocessing, applicability and known limitations.
- **Metric** describes a versioned measurement, including formula, unit, direction, aggregation methods and levels, required reference, validity conditions, missing-data policy and uncertainty policy.
- **Metric Result** records one Trial-specific evaluation of one exact Baseline and Metric version against a specific Dataset Snapshot, Split Manifest and reference version.

The schemas and examples live in the companion Protocol repository:
- `schema/baseline.schema.json`
- `schema/metric.schema.json`
- `schema/metric_result.schema.json`

## Executable validation

`serve_reel/code/common/research_metrics.py` provides:

- `validate_metric_result_bundle(...)`: verifies registry IDs and versions; Experiment, Protocol, Run, Trial, Snapshot and Split links; Run-to-Baseline pinning; frozen Protocol-to-Metric pinning; baseline applicability against Trial conditions; reference compatibility; units; aggregation method; sample accounting; uncertainty requirements; and completed execution provenance for computed results.

The validator returns consistency errors. It does not calculate the metric, validate the underlying reference annotations, or make a scientific approval decision.

## Sample accounting

For every Metric Result:

`sample_count = valid_count + excluded_count + not_evaluated_count`

This makes missing or unevaluated observations explicit. A `not_assessed` result cannot report a numeric value and must account for its entire sample set as not evaluated. A `computed` result requires at least one valid observation and a completed Run and Trial.

## Scientific safeguards

- 2D pixel localization error is not MPJPE.
- A 3D metric requires a valid 3D reference, coordinate frame and alignment policy.
- PCK/OKS require explicit threshold and normalization definitions.
- Temporal smoothness is not a substitute for spatial accuracy.
- Raw model confidence values are not comparable across architectures without calibration.
- Participant/serve clustering must be respected in uncertainty estimation.

The current implementation is a contract-validation layer. Metric computation, statistical comparison, persistent registry storage and scientific sign-off remain separate work.
