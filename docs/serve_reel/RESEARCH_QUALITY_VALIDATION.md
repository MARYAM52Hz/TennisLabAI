# Research quality and validation engine (implementation status)

This module provides deterministic builders for three versioned sidecar artifacts:
- Dataset quality report;
- Scientific validation report;
- Research report manifest.

It intentionally does not run image-quality models, infer calibration quality, compute pose metrics, or approve scientific use. Those require pipeline-specific evidence and reference data. The module validates supplied assessments and derives task eligibility from explicit required-dimension states.

## Task eligibility

`evaluate_task_eligibility` takes an analysis-to-required-dimensions mapping and explicit dimension statuses. Missing or unassessed dimensions never become passes. A failed or not-applicable required dimension makes the task ineligible; pending/unassessed dimensions leave it not assessed; limitations propagate to `eligible_with_limitations`.

## No composite score

The v1 implementation does not calculate an overall dataset score. Independent dimensions and task-specific eligibility remain visible.

## Scientific validation

A passed validation cannot be emitted with reference kind `none`. Metric values must be finite, units are required, and confidence intervals must be ordered. The builder does not choose acceptance thresholds; the experiment protocol must declare them.

## Research report manifest

The manifest records the research question, dataset snapshot references, source-code commit, model/preprocessing/calibration artifacts, quality and validation report references, inclusion/exclusion criteria, participant split policy and limitations. It is an index for reproducibility, not a manuscript generator or publication authorization.

## Known boundaries

- No actual video/image QC algorithms are implemented here.
- No pose, event-timing, calibration or biomechanical metric is scientifically validated by these builders.
- Human review and scientific approval remain separate decisions.
- Privacy/consent checks are represented by references and release metadata; they must be enforced by the study governance workflow.
