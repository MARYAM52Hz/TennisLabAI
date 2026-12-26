"""Cross-artifact tests for Baseline, Metric and Metric Result validation."""
import copy
import json
import os
import pathlib
import unittest

from serve_reel.code.common.research_metrics import validate_metric_result_bundle

PROTOCOL_ROOT = pathlib.Path(os.environ.get("TENNISLABAI_PROTOCOL_ROOT", "protocol-schema"))
EXAMPLES = PROTOCOL_ROOT / "schema" / "examples"


def load_example(name):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


class ResearchMetricValidationTests(unittest.TestCase):
    def setUp(self):
        self.baseline = load_example("baseline.example.json")
        self.metric = load_example("metric.example.json")
        self.experiment = load_example("experiment.example.json")
        self.protocol = load_example("experiment_protocol.example.json")
        self.snapshot = load_example("dataset_snapshot.example.json")
        self.split = load_example("split_manifest.example.json")
        self.run = load_example("run.example.json")
        self.trial = load_example("trial.example.json")
        self.result = load_example("metric_result.example.json")

    def validate(self):
        return validate_metric_result_bundle(
            baseline=self.baseline,
            metric=self.metric,
            experiment=self.experiment,
            protocol=self.protocol,
            snapshot=self.snapshot,
            split_manifest=self.split,
            run=self.run,
            trial=self.trial,
            result=self.result,
        )

    def test_not_assessed_example_is_a_consistent_bundle(self):
        self.assertEqual(self.validate(), [])

    def test_rejects_metric_version_mismatch(self):
        self.result["metric_ref"]["version"] = "9.9.9"
        self.assertTrue(any("metric version" in e for e in self.validate()))

    def test_rejects_baseline_not_pinned_by_run(self):
        self.run["method"]["baseline_ref"]["version"] = "9.9.9"
        self.assertTrue(any("Run baseline_ref version" in e for e in self.validate()))

    def test_rejects_metric_not_declared_in_protocol(self):
        self.protocol["outcomes"]["primary"][0]["metric_id"] = "OTHER-METRIC"
        self.assertTrue(any("not declared" in e for e in self.validate()))

    def test_frozen_protocol_requires_exact_metric_version(self):
        self.protocol["outcomes"]["primary"][0]["metric_definition_ref"]["version"] = "9.9.9"
        self.assertTrue(any("Frozen Protocol" in e for e in self.validate()))

    def test_rejects_reference_incompatible_with_metric(self):
        self.result["reference"]["type"] = "motion_capture_3d"
        self.assertTrue(any("reference type" in e for e in self.validate()))

    def test_rejects_unit_mismatch(self):
        self.result["result"]["unit"] = "millimeter"
        self.assertTrue(any("unit" in e for e in self.validate()))

    def test_rejects_sample_accounting_mismatch(self):
        self.result["result"]["not_evaluated_count"] = 1199
        self.assertTrue(any("sample accounting" in e for e in self.validate()))

    def test_not_assessed_result_cannot_claim_evaluated_samples(self):
        self.result["result"]["not_evaluated_count"] = 1199
        self.result["result"]["valid_count"] = 1
        self.assertTrue(any("Not-assessed result" in e for e in self.validate()))

    def test_rejects_baseline_inapplicable_to_trial_view(self):
        self.baseline["applicability"]["views"] = ["back"]
        self.assertTrue(any("not applicable" in e for e in self.validate()))

    def test_computed_result_requires_completed_run_and_trial(self):
        self.result["status"] = "computed"
        self.result["result"].update({
            "value": 4.2, "valid_count": 1200, "excluded_count": 0,
            "not_evaluated_count": 0
        })
        self.result["uncertainty"].update({
            "method": "bootstrap", "confidence_level": 0.95,
            "lower": 3.9, "upper": 4.5
        })
        self.assertTrue(any("completed Run" in e for e in self.validate()))
        self.run["status"] = "completed"
        self.trial["status"] = "completed"
        self.run["environment"]["code_commit"] = self.result["computation"]["code_commit"]
        self.assertEqual(self.validate(), [])

    def test_computed_result_must_follow_metric_uncertainty_policy(self):
        self.result["status"] = "computed"
        self.result["result"].update({
            "value": 4.2, "valid_count": 1200, "excluded_count": 0,
            "not_evaluated_count": 0
        })
        self.uncertainty = self.result["uncertainty"]
        self.uncertainty.update({
            "method": "confidence_interval", "confidence_level": 0.95,
            "lower": 3.9, "upper": 4.5
        })
        self.run["status"] = "completed"
        self.trial["status"] = "completed"
        self.run["environment"]["code_commit"] = self.result["computation"]["code_commit"]
        self.assertTrue(any("uncertainty method" in e for e in self.validate()))

    def test_rejects_non_finite_computed_metric_value(self):
        self.result["status"] = "computed"
        self.result["result"].update({
            "value": float("nan"), "valid_count": 1200,
            "excluded_count": 0, "not_evaluated_count": 0,
        })
        self.result["uncertainty"].update({
            "method": "bootstrap", "confidence_level": 0.95,
            "lower": 1.0, "upper": 2.0,
        })
        self.run["status"] = "completed"
        self.trial["status"] = "completed"
        self.run["environment"]["code_commit"] = self.result["computation"]["code_commit"]
        self.assertTrue(any("finite numeric value" in e for e in self.validate()))

    def test_rejects_non_finite_confidence_interval_bounds(self):
        self.result["status"] = "computed"
        self.result["result"].update({
            "value": 1.5, "valid_count": 1200,
            "excluded_count": 0, "not_evaluated_count": 0,
        })
        self.result["uncertainty"].update({
            "method": "bootstrap", "confidence_level": 0.95,
            "lower": float("-inf"), "upper": 2.0,
        })
        self.run["status"] = "completed"
        self.trial["status"] = "completed"
        self.run["environment"]["code_commit"] = self.result["computation"]["code_commit"]
        self.assertTrue(any("finite numeric lower" in e for e in self.validate()))

    def test_rejects_result_from_different_split(self):
        self.result["split_manifest_id"] = "OTHER-SPLIT"
        self.assertTrue(any("Split Manifest" in e for e in self.validate()))


if __name__ == "__main__":
    unittest.main()
