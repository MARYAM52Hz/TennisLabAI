# Statistical Comparison Engine (EM-02D-03)

## Implemented methods

The first statistical layer supports:
- participant-cluster bootstrap percentile confidence intervals;
- participant-cluster paired sign-flip permutation tests (exact enumeration for up to 16 participants, seeded Monte Carlo above that);
- paired standardized effect size (Cohen's dz from participant-level mean differences);
- Holm and Benjamini-Hochberg p-value adjustment.

The engine currently fails closed for statistical methods declared in the Protocol schema but not implemented in this version, including paired t-tests, Wilcoxon signed-rank and mixed-effects models.

## Estimands and aggregation

- `typical_participant`: aggregate observations to serve means, average serves within participant, then give participants equal weight.
- `typical_serve`: aggregate observations within each serve, then give each serve equal weight. Participant clusters are still resampled together.
- `typical_keypoint_observation`: pool valid paired keypoint differences for the point estimate, while resampling whole participant clusters to preserve within-participant dependence.

These estimands answer different questions and must be declared before evaluation. They must not be interchanged after seeing results.

## Cluster bootstrap

The bootstrap resamples participants with replacement. For participant- and serve-level estimands, serves are resampled within each selected participant. It returns a percentile confidence interval, the point estimate, cluster/sample counts, resampling unit, seed and number of resamples.

At least two independent participant clusters are required. The result is not valid if participant IDs are missing or if participants are not independent under the study design.

## Paired sign-flip permutation

The permutation test flips the sign of all paired differences within a participant as one cluster. It never flips individual frames or keypoints independently. Exact enumeration is used for up to 16 participant clusters; larger samples use seeded Monte Carlo permutations with the plus-one p-value correction.

The alternative is two-sided by default. A directional alternative must be prespecified and scientifically justified.

## Multiplicity

Holm family-wise error control and Benjamini-Hochberg false-discovery-rate adjustment are implemented. The Comparison Protocol must define the hypothesis family. Null p-values remain null and are not included in adjustment.

**Current limitation:** the executable engine currently adjusts every non-null p-value emitted by one computation call (overall plus all declared one-dimensional strata) as a single family. The Protocol's `family_definition` is free text and is not parsed or checked against machine-readable hypothesis IDs. Therefore, a written family definition is not proof that the computed family matches a pre-registered family. Treat multiplicity-controlled subgroup output as exploratory until a versioned hypothesis-family manifest and membership validation are implemented.


## Stratified comparison (EM-02D-04)

When a Comparison declares one or more stratification dimensions, the engine emits:
- one overall estimate for each candidate/reference comparison; and
- separate one-dimensional estimates for each declared dimension and observed stratum.

Dimensions are analyzed independently. The engine does not create Cartesian interaction tables. Current canonical field mappings are:
- `joint` → `joint_id`;
- `view` → `view`;
- `serve_phase` → `serve_phase`;
- `video_quality` → `video_quality_tier` (or `video_quality`);
- `acquisition_track` → `acquisition_track`;
- `camera_status` → `camera_status`;
- `participant_group` → `participant_group`.

For each matched sample, reference and candidate stratum labels must agree. A mismatch invalidates the pairing rather than silently assigning the sample to either group. Missing labels are retained as an explicit null/unclassified stratum; they are not dropped. Unsupported/custom dimensions fail closed until an explicit field mapping is implemented.

The Comparison's `minimum_cluster_count` applies to each stratum. A stratum below this number of independent participants is returned as `not_estimable`, with its sample accounting retained and no inferential estimate. The overall estimate uses the existing minimum of two participant clusters. All computed p-values in the generated result set are adjusted together under the Comparison's declared multiple-comparison method; the pre-registered family definition must therefore describe the intended family of overall and stratified hypotheses.

Stratified estimates are exploratory unless the dimensions, minimum cluster count, estimands, and multiplicity family were prespecified. Sparse strata, unclassified records, and subgroup imbalance must be shown in the report. One-dimensional subgroup findings do not establish interaction effects; those require a separately specified and validated interaction model.


## Boundaries and limitations

- The engine calculates paired differences only from valid pairs; failed and excluded observations remain separately accounted for by the Pairing Engine.
- The direction of a favorable result must be interpreted using the referenced Metric's direction. Effect estimates retain the declared candidate/reference contrast.
- The current implementation provides one-dimensional stratified inference for the declared canonical dimensions; it does not provide interaction models, mixed-effects models, equivalence/non-inferiority tests, power analysis, or automatic assumption diagnostics.
- The bootstrap and permutation methods are computational procedures, not scientific approval. Reference validity, sampling design, participant independence and prespecified analysis remain subject to scientific review.


## Comparison artifact compatibility

The TennisLabAI CI checkout pins the companion Protocol schema revision used by the Comparison and Metric Observation Set contracts. An integration test constructs a Comparison result from paired sample observations and validates the computed artifact against `schema/comparison.schema.json`. This checks structural compatibility only; it does not independently validate statistical assumptions or scientific conclusions.


## Report rendering and participant accounting

The Comparison Result now carries the number of independent participant clusters represented in its valid paired observations. This count is distinct from the number of serves, frames or keypoint observations and is included in each report row. The report builder interprets the Metric direction only after normalizing the effect contrast to candidate-minus-reference. A favorable sign is not a superiority claim; adjusted statistical evidence and practical significance are reported separately.
