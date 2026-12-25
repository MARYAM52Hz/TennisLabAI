"""Tests for participant-clustered comparison statistics."""
import unittest

from serve_reel.code.common.research_statistics import (
    adjust_p_values,
    cluster_bootstrap_paired_difference,
    compute_comparison_statistics,
    paired_cluster_sign_flip_test,
)


def pair(participant, serve, difference):
    return {
        "identity": {
            "participant_id": participant,
            "serve_id": serve,
            "joint_id": "right_elbow",
        },
        "candidate_minus_reference": difference,
    }


class ClusterBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.pairs = [
            pair("P-01", "S-01", 1.0),
            pair("P-01", "S-02", 3.0),
            pair("P-02", "S-03", 5.0),
            pair("P-02", "S-04", 7.0),
        ]

    def test_bootstrap_is_reproducible_with_fixed_seed(self):
        first = cluster_bootstrap_paired_difference(
            self.pairs, estimand="typical_participant",
            n_resamples=500, seed=17,
        )
        second = cluster_bootstrap_paired_difference(
            self.pairs, estimand="typical_participant",
            n_resamples=500, seed=17,
        )
        self.assertEqual(first, second)
        self.assertEqual(first["estimate"], 4.0)
        self.assertLessEqual(first["lower"], first["upper"])
        self.assertEqual(first["resampling_unit"], "participant")

    def test_typical_participant_does_not_weight_by_number_of_observations(self):
        values = [
            pair("P-01", "S-01", 0.0),
            pair("P-01", "S-01", 0.0),
            pair("P-01", "S-02", 0.0),
            pair("P-02", "S-03", 10.0),
        ]
        result = cluster_bootstrap_paired_difference(
            values, estimand="typical_participant",
            n_resamples=300, seed=1,
        )
        self.assertEqual(result["estimate"], 5.0)

    def test_typical_serve_uses_serve_level_aggregation(self):
        result = cluster_bootstrap_paired_difference(
            self.pairs, estimand="typical_serve",
            n_resamples=300, seed=2,
        )
        self.assertEqual(result["estimate"], 4.0)
        self.assertEqual(result["n_serves"], 4)

    def test_requires_two_independent_participants(self):
        with self.assertRaisesRegex(ValueError, "two independent participant"):
            cluster_bootstrap_paired_difference(
                [pair("P-01", "S-01", 1.0), pair("P-01", "S-02", 2.0)],
                n_resamples=200,
            )


class PairedPermutationTests(unittest.TestCase):
    def test_exact_participant_sign_flip(self):
        result = paired_cluster_sign_flip_test([
            pair("P-01", "S-01", 1.0),
            pair("P-02", "S-02", 2.0),
            pair("P-03", "S-03", 3.0),
        ])
        self.assertEqual(result["method"], "exact_participant_sign_flip")
        self.assertGreaterEqual(result["p_value"], 0)
        self.assertLessEqual(result["p_value"], 1)
        self.assertEqual(result["n_participants"], 3)

    def test_monte_carlo_permutation_is_reproducible(self):
        values = [pair("P-%02d" % i, "S-%02d" % i, i + 1.0)
                  for i in range(1, 18)]
        first = paired_cluster_sign_flip_test(values, seed=42, monte_carlo_samples=500)
        second = paired_cluster_sign_flip_test(values, seed=42, monte_carlo_samples=500)
        self.assertEqual(first, second)
        self.assertEqual(first["method"], "monte_carlo_participant_sign_flip")


class MultipleComparisonTests(unittest.TestCase):
    def test_holm_adjustment_is_monotone_in_sorted_p_values(self):
        adjusted = adjust_p_values([0.04, 0.01, 0.03], method="holm")
        self.assertEqual(adjusted, [0.06, 0.03, 0.06])

    def test_benjamini_hochberg_adjustment(self):
        adjusted = adjust_p_values([0.04, 0.01, 0.03], method="benjamini_hochberg")
        self.assertAlmostEqual(adjusted[1], 0.03)
        self.assertAlmostEqual(adjusted[2], 0.04)
        self.assertAlmostEqual(adjusted[0], 0.04)

    def test_none_values_are_preserved(self):
        self.assertEqual(adjust_p_values([0.01, None, 0.03], "holm"),
                         [0.03, None, 0.03])


class ComparisonStatisticsIntegrationTests(unittest.TestCase):
    def test_computes_declared_cluster_bootstrap_for_multiple_arms(self):
        comparison = {
            "analysis_plan": {
                "estimand": "typical_participant",
                "statistical_method": "cluster_bootstrap",
                "resampling_unit": "participant",
                "confidence_level": 0.95,
                "effect_definition": "candidate_minus_reference",
                "multiple_comparison_policy": {"method": "none"},
            }
        }
        paired = {
            "status": "paired",
            "comparisons": [{
                "status": "paired",
                "reference_arm_id": "base",
                "candidate_arm_id": "cand",
                "counts": {"matched_sample_count": 4, "valid_pair_count": 4},
                "pairs": [
                    pair("P-01", "S-01", 1.0),
                    pair("P-01", "S-02", 2.0),
                    pair("P-02", "S-03", 3.0),
                    pair("P-02", "S-04", 4.0),
                ],
            }],
        }
        result = compute_comparison_statistics(
            comparison=comparison, pairing_result=paired,
            n_resamples=300, seed=9,
        )
        self.assertEqual(result["status"], "computed")
        self.assertEqual(result["results"][0]["effect_estimate"], 2.5)
        self.assertEqual(result["results"][0]["uncertainty"]["method"], "cluster_bootstrap")

    def test_fails_closed_for_unsupported_effect_definition(self):
        result = compute_comparison_statistics(
            comparison={"analysis_plan": {
                "estimand": "typical_participant",
                "statistical_method": "descriptive_only",
                "resampling_unit": "participant",
                "effect_definition": "ratio_candidate_to_reference",
            }},
            pairing_result={"status": "paired", "comparisons": []},
        )
        self.assertEqual(result["status"], "invalid")
        self.assertTrue(any("effect definition is not implemented" in error
                            for error in result["errors"]))

    def test_fails_closed_for_unsupported_statistical_method(self):
        result = compute_comparison_statistics(
            comparison={"analysis_plan": {
                "estimand": "typical_participant",
                "statistical_method": "wilcoxon_signed_rank",
                "resampling_unit": "participant",
            }},
            pairing_result={"status": "paired", "comparisons": []},
        )
        self.assertEqual(result["status"], "invalid")
        self.assertTrue(any("not implemented" in error for error in result["errors"]))


if __name__ == "__main__":
    unittest.main()
