"""Tests for deterministic Research Comparison Report generation."""
import copy
import json
import os
import pathlib
import unittest

from serve_reel.code.common.research_comparison_report import build_comparison_report


class ComparisonReportBuilderTests(unittest.TestCase):
    def setUp(self):
        self.metric = {
            "artifact_type": "metric", "metric_id": "M-1",
            "version": "1.0.0", "direction": "minimize", "unit": "pixels",
        }
        self.comparison = {
            "artifact_type": "comparison", "schema_version": "1.0.0",
            "comparison_id": "CMP-1", "status": "computed",
            "metric_ref": {"metric_id": "M-1", "version": "1.0.0"},
            "analysis_plan": {
                "effect_definition": "candidate_minus_reference",
                "multiple_comparison_policy": {"method": "holm", "alpha": 0.05},
            },
            "results": [{
                "reference_arm_id": "base", "candidate_arm_id": "candidate",
                "stratum": {"joint": "right_elbow"}, "status": "computed",
                "matched_sample_count": 12, "valid_pair_count": 10,
                "unmatched_reference_count": 1, "unmatched_candidate_count": 0,
                "failed_reference_count": 0, "failed_candidate_count": 1,
                "excluded_reference_count": 0, "excluded_candidate_count": 0,
                "not_evaluated_reference_count": 1, "not_evaluated_candidate_count": 0,
                "invalid_reference_count": 0, "invalid_candidate_count": 0,
                "participant_count": 6, "effect_estimate": -0.5,
                "uncertainty": {"method": "cluster_bootstrap", "confidence_level": 0.95,
                                "lower": -0.8, "upper": -0.2},
                "p_value": 0.01, "adjusted_p_value": 0.03, "effect_size": -0.4,
            }],
        }

    def build(self, comparison=None, metric=None):
        return build_comparison_report(
            comparison=comparison or self.comparison,
            metric=metric or self.metric,
            report_id="REPORT-1", generated_at="2026-12-25T05:30:00Z",
            generator_repository="MARYAM52Hz/TennisLabAI",
            generator_commit="a" * 40,
        )

    def test_minimize_metric_interprets_negative_candidate_minus_reference(self):
        report = self.build()
        result = report["results"][0]
        self.assertEqual(result["directional_reading"], "metric_direction_favors_candidate")
        self.assertEqual(result["statistical_evidence"], "adjusted_p_below_alpha")
        self.assertEqual(result["counts"]["participant_count"], 6)
        self.assertEqual(result["practical_significance"], "not_assessed")
        self.assertEqual(report["scientific_approval"], "not_approved")

    def test_reference_minus_candidate_is_normalized_before_interpretation(self):
        comparison = copy.deepcopy(self.comparison)
        comparison["analysis_plan"]["effect_definition"] = "reference_minus_candidate"
        comparison["results"][0]["effect_estimate"] = 0.5
        comparison["results"][0]["uncertainty"]["lower"] = 0.2
        comparison["results"][0]["uncertainty"]["upper"] = 0.8
        report = self.build(comparison=comparison)
        result = report["results"][0]
        self.assertEqual(result["effect_estimate"], -0.5)
        self.assertEqual(result["uncertainty"]["lower"], -0.8)
        self.assertEqual(result["uncertainty"]["upper"], -0.2)
        self.assertEqual(result["directional_reading"], "metric_direction_favors_candidate")

    def test_maximize_metric_uses_opposite_direction(self):
        metric = dict(self.metric, direction="maximize")
        report = self.build(metric=metric)
        self.assertEqual(report["results"][0]["directional_reading"],
                         "metric_direction_favors_reference")

    def test_target_range_has_no_directional_winner(self):
        metric = dict(self.metric, direction="target_range")
        report = self.build(metric=metric)
        self.assertEqual(report["results"][0]["directional_reading"], "not_interpretable")

    def test_metric_version_mismatch_is_rejected(self):
        metric = dict(self.metric, version="2.0.0")
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.build(metric=metric)

    def test_missing_accounting_is_rejected_instead_of_defaulted(self):
        comparison = copy.deepcopy(self.comparison)
        del comparison["results"][0]["failed_candidate_count"]
        with self.assertRaisesRegex(ValueError, "failed_candidate_count"):
            self.build(comparison=comparison)

    def test_non_finite_effect_is_rejected(self):
        comparison = copy.deepcopy(self.comparison)
        comparison["results"][0]["effect_estimate"] = float("nan")
        with self.assertRaisesRegex(ValueError, "finite number"):
            self.build(comparison=comparison)

    def test_empty_computed_comparison_is_rejected(self):
        comparison = copy.deepcopy(self.comparison)
        comparison["results"] = []
        with self.assertRaisesRegex(ValueError, "at least one result"):
            self.build(comparison=comparison)

    def test_report_matches_pinned_protocol_schema(self):
        root = os.environ.get("TENNISLABAI_PROTOCOL_ROOT")
        if not root:
            self.skipTest("Protocol checkout is required for schema integration")
        from jsonschema import Draft202012Validator
        schema_path = pathlib.Path(root) / "schema" / "comparison_report.schema.json"
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        report = self.build()
        errors = list(Draft202012Validator(schema).iter_errors(report))
        self.assertEqual(errors, [], "\\n".join(error.message for error in errors))


if __name__ == "__main__":
    unittest.main()
