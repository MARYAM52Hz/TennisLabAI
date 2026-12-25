# Pose Benchmark Design: Model-Level and Joint-Level Evaluation

**Status:** proposed benchmark protocol; not an executed experiment or validated result.

## 1. Research question

Does a frozen joint-level adaptive pose selection/fusion method improve 2D tennis-serve keypoint localization over individual pose-estimation baselines, while maintaining or improving performance across views and recording conditions?

The benchmark evaluates 2D localization only. It does not establish 3D reconstruction accuracy or biomechanical validity.

## 2. Comparison arms

Register each method as an immutable Baseline version, including exact model variant/weights, implementation commit, preprocessing, postprocessing, input/output coordinate spaces, keypoint schema and applicability.

Recommended arms:
- Individual model baselines (each model evaluated independently).
- A fixed, non-adaptive fusion baseline if a defensible fusion rule is available.
- The proposed joint-level adaptive selector/fusion method.
- Optional diagnostic oracle upper bound, clearly labeled **oracle-only** and excluded from deployable-model ranking.

The oracle upper bound may choose the lowest-error model for each joint using reference error on the evaluated sample. Because it uses the answer being evaluated, it is not a deployable method and must never be used to select the production model or claim achievable performance.

## 3. Leakage-safe model selection

Use participant-disjoint train, validation and test partitions for claims about unseen-player generalization.

- Train: fit model parameters and any learned gating/selection parameters.
- Validation: calibrate model confidence/uncertainty, choose fusion weights, thresholds, abstention rules and hyperparameters.
- Test: evaluate the fully frozen selector once under the prespecified analysis plan.

The selector must not choose the best model for a joint by inspecting that joint's test-set reference error. That would turn the test set into a model-selection set and produce an optimistically biased result.

If a participant-disjoint design is not feasible, state the narrower generalization target explicitly and use a grouped split appropriate to that target. Frame-wise random splitting is not acceptable for unseen-player claims.

## 4. Reference and metric

For the primary 2D benchmark, use a versioned human-reviewed/adjudicated 2D reference in original-image pixel coordinates, with:
- the exact canonical keypoint schema and mapping;
- visibility/occlusion policy;
- annotation and adjudication protocol versions;
- annotator and adjudicator counts;
- disagreement/uncertainty assessment;
- immutable correction history.

Primary metric proposal: mean Euclidean 2D keypoint localization error in original-image pixels, with participant-level aggregation and equal participant weighting. Report the exact eligible keypoint/visibility policy and retain failed, excluded and unevaluated counts.

This metric is not MPJPE. A separate 3D benchmark requires a validated 3D reference, a declared world coordinate frame and an explicit alignment policy.

## 5. Primary and secondary estimands

- **Primary:** overall participant-level mean 2D keypoint error for the frozen candidate versus the prespecified reference baseline.
- **Secondary:** per-joint and per-view effects, with participant-cluster uncertainty.
- **Robustness:** effects by video-quality tier, blur level, occlusion level, acquisition track (Field/Laboratory) and camera status (fixed/moving/mixed).
- **Operational diagnostics:** detection coverage, inference failures, abstention rate and latency, reported separately from localization accuracy.

Do not collapse these outcomes into one unvalidated composite score. A lower average error can coexist with poor performance on a critical joint or a specific recording condition.

## 6. Joint-level selection behavior

For every joint/frame, retain:
- each model's raw prediction and confidence;
- calibrated confidence/uncertainty, where calibration is available;
- visibility and occlusion state;
- model disagreement and temporal-consistency evidence;
- selected source model or fusion rule;
- final estimate, uncertainty and selection reason.

The selector may choose one model, fuse compatible estimates, or abstain when evidence is insufficient. Raw confidence scores from different models must not be compared directly without calibration. Model predictions and fused outputs remain distinct from human-verified annotations.

## 7. Statistical analysis

Use paired identity matching on participant, serve, stream, view, presentation timestamp and joint as appropriate. Resample at the participant level for unseen-player inference; frames and keypoints are nested observations, not independent participants.

Prespecify:
- estimand and aggregation unit;
- effect contrast and metric direction;
- confidence interval method and confidence level;
- permutation/bootstrap method and random seed policy;
- multiplicity family for per-joint/per-view/robustness hypotheses;
- minimum independent participant count for subgroup estimates;
- missingness and model-failure policy.

Sparse strata remain visible as not estimable. They are not silently omitted or promoted to confirmatory findings.

## 8. Scientific interpretation and approval

A favorable effect direction is not sufficient to claim superiority. Interpret the effect with its uncertainty, adjusted statistical evidence, practical threshold (if prespecified), sample coverage and limitations.

The benchmark validator checks suitability and provenance. Scientific approval, interpretation of practical importance and dataset-release approval remain separate human decisions.

## 9. Execution checklist

Before the final test run:
1. Freeze exact Baseline and Metric versions.
2. Freeze the participant-level split and confirm no participant overlap.
3. Adjudicate and version the reference subset.
4. Calibrate confidence/uncertainty and tune the selector on validation data only.
5. Freeze selector parameters and the statistical analysis plan.
6. Verify all arm/Trial/Metric Result/Observation Set links.
7. Run the test evaluation once and preserve all failures and sample accounting.
8. Generate the stratified comparison report and complete human scientific review.
