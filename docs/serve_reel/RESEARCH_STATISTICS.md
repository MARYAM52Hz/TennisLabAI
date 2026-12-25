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

## Boundaries and limitations

- The engine calculates paired differences only from valid pairs; failed and excluded observations remain separately accounted for by the Pairing Engine.
- The direction of a favorable result must be interpreted using the referenced Metric's direction. Effect estimates retain the declared candidate/reference contrast.
- The current implementation does not provide stratified statistical inference, mixed-effects models, equivalence/non-inferiority tests, power analysis, or automatic assumption diagnostics.
- The bootstrap and permutation methods are computational procedures, not scientific approval. Reference validity, sampling design, participant independence and prespecified analysis remain subject to scientific review.


## Comparison artifact compatibility

The TennisLabAI CI checkout pins the companion Protocol schema revision used by the Comparison and Metric Observation Set contracts. An integration test constructs a Comparison result from paired sample observations and validates the computed artifact against `schema/comparison.schema.json`. This checks structural compatibility only; it does not independently validate statistical assumptions or scientific conclusions.
