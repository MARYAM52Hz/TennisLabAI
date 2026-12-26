"""Tests for comparison pairing and Metric Observation Set provenance."""
import copy
import unittest

from serve_reel.code.common.research_comparison import (
    pair_comparison_observations,
    validate_metric_observation_set_link,
)


def row(serve, joint, value, status="valid"):
    return {
        "participant_id": "P-01",
        "serve_id": serve,
        "stream_id": "SIDE-01",
        "view": "side",
        "frame_timestamp_ms": 120,
        "joint_id": joint,
        "value": value,
        "status": status,
        "failure_reason": "model_no_detection" if status == "inference_failed" else None,
    }


def comparison():
    return {
        "artifact_type": "comparison",
        "pairing": {
            "key_fields": ["participant_id", "serve_id", "stream_id", "view",
                           "frame_timestamp_ms", "joint_id"],
            "matching_strategy": "strict_identity",
            "unmatched_policy": "fail_comparison",
            "failed_prediction_policy": "retain_missing_and_report",
        },
        "arms": [
            {"arm_id": "base", "role": "reference"},
            {"arm_id": "candidate-a", "role": "candidate"},
            {"arm_id": "candidate-b", "role": "candidate"},
        ],
    }


class ComparisonPairingTests(unittest.TestCase):
    def test_rejects_unimplemented_failed_prediction_policy(self):
        config = comparison()
        config["pairing"]["failed_prediction_policy"] = "count_as_failure"
        result = pair_comparison_observations(
            comparison=config,
            observation_records_by_arm={
                "base": [row("S-01", "right_elbow", 4.0)],
                "candidate-a": [row("S-01", "right_elbow", 3.0)],
                "candidate-b": [row("S-01", "right_elbow", 3.5)],
            },
        )
        self.assertEqual(result["status"], "invalid")
        self.assertTrue(any("not implemented" in error for error in result["errors"]))

    def setUp(self):
        self.reference = [row("S-01", "right_elbow", 4.0),
                          row("S-01", "right_wrist", 5.0)]
        self.candidate_a = [row("S-01", "right_elbow", 3.0),
                            row("S-01", "right_wrist", 4.0)]
        self.candidate_b = [row("S-01", "right_elbow", 3.5),
                            row("S-01", "right_wrist", 4.5)]

    def test_pairs_multiple_candidates_against_one_reference(self):
        result = pair_comparison_observations(
            comparison=comparison(),
            observation_records_by_arm={
                "base": self.reference,
                "candidate-a": self.candidate_a,
                "candidate-b": self.candidate_b,
            },
        )
        self.assertEqual(result["status"], "paired")
        self.assertEqual(len(result["comparisons"]), 2)
        self.assertEqual(result["comparisons"][0]["counts"]["valid_pair_count"], 2)
        self.assertEqual(
            [p["candidate_minus_reference"] for p in result["comparisons"][0]["pairs"]],
            [-1.0, -1.0],
        )

    def test_failed_prediction_is_retained_and_not_given_a_fake_value(self):
        candidate = [row("S-01", "right_elbow", 3.0),
                     row("S-01", "right_wrist", None, "inference_failed")]
        result = pair_comparison_observations(
            comparison=comparison(),
            observation_records_by_arm={
                "base": self.reference,
                "candidate-a": candidate,
                "candidate-b": self.candidate_b,
            },
        )
        paired = result["comparisons"][0]
        self.assertEqual(paired["counts"]["failed_candidate_count"], 1)
        self.assertEqual(paired["counts"]["valid_pair_count"], 1)
        self.assertIsNone(paired["pairs"][1]["candidate_minus_reference"])
        self.assertEqual(paired["pairs"][1]["candidate_status"], "inference_failed")

    def test_duplicate_identity_is_rejected(self):
        candidate = self.candidate_a + [copy.deepcopy(self.candidate_a[0])]
        result = pair_comparison_observations(
            comparison=comparison(),
            observation_records_by_arm={
                "base": self.reference,
                "candidate-a": candidate,
                "candidate-b": self.candidate_b,
            },
        )
        self.assertEqual(result["status"], "invalid")
        self.assertTrue(any("duplicate" in error for error in result["errors"]))

    def test_unmatched_samples_fail_strict_identity(self):
        candidate = self.candidate_a[:1]
        result = pair_comparison_observations(
            comparison=comparison(),
            observation_records_by_arm={
                "base": self.reference,
                "candidate-a": candidate,
                "candidate-b": self.candidate_b,
            },
        )
        self.assertEqual(result["status"], "invalid")
        self.assertTrue(any("identical observation identity sets" in error
                            for error in result["errors"]))

    def test_common_intersection_reports_unmatched_samples(self):
        config = comparison()
        config["pairing"]["matching_strategy"] = "common_intersection"
        config["pairing"]["unmatched_policy"] = "report_unpaired"
        result = pair_comparison_observations(
            comparison=config,
            observation_records_by_arm={
                "base": self.reference,
                "candidate-a": self.candidate_a[:1],
                "candidate-b": self.candidate_b,
            },
        )
        self.assertEqual(result["status"], "paired")
        self.assertEqual(result["comparisons"][0]["counts"]["matched_sample_count"], 1)
        self.assertEqual(result["comparisons"][0]["counts"]["unmatched_reference_count"], 1)

    def test_all_failed_pairs_are_not_estimable(self):
        failed_reference = [row("S-01", "right_elbow", None, "inference_failed")]
        failed_candidate = [row("S-01", "right_elbow", None, "inference_failed")]
        config = comparison()
        config["arms"] = config["arms"][:2]
        result = pair_comparison_observations(
            comparison=config,
            observation_records_by_arm={
                "base": failed_reference,
                "candidate-a": failed_candidate,
            },
        )
        self.assertEqual(result["status"], "not_estimable")
        self.assertEqual(result["comparisons"][0]["status"], "not_estimable")
        self.assertEqual(result["comparisons"][0]["counts"]["valid_pair_count"], 0)

    def test_missing_identity_field_is_rejected(self):
        candidate = [dict(self.candidate_a[0])]
        del candidate[0]["joint_id"]
        result = pair_comparison_observations(
            comparison=comparison(),
            observation_records_by_arm={
                "base": self.reference,
                "candidate-a": candidate,
                "candidate-b": self.candidate_b,
            },
        )
        self.assertEqual(result["status"], "invalid")
        self.assertTrue(any("missing identity field" in error for error in result["errors"]))


class MetricObservationSetLinkTests(unittest.TestCase):
    def test_exact_metric_result_and_observation_manifest_link(self):
        result = {
            "artifact_type": "metric_result",
            "observation_set_ref": {
                "artifact_id": "OBS-1", "artifact_type": "metric_observation_set",
                "version": "1.0.0"
            },
            "metric_ref": {"metric_id": "M-1", "version": "1.0.0"},
            "baseline_ref": {"baseline_id": "B-1", "version": "1.0.0"},
            "experiment_id": "E-1", "run_id": "R-1", "trial_id": "T-1",
            "dataset_snapshot_id": "D-1", "split_manifest_id": "S-1",
            "evaluated_sample_set": {
                "sample_unit": "keypoint_observation", "sample_count": 2,
                "sample_set_digest": "a" * 64
            },
            "reference": {"type": "human_verified_2d", "version": "REF-1",
                          "artifact_id": None},
        }
        observation_set = {
            "artifact_type": "metric_observation_set", "schema_version": "1.0.0",
            "observation_set_id": "OBS-1",
            "metric_ref": {"metric_id": "M-1", "version": "1.0.0"},
            "baseline_ref": {"baseline_id": "B-1", "version": "1.0.0"},
            "experiment_id": "E-1", "run_id": "R-1", "trial_id": "T-1",
            "dataset_snapshot_id": "D-1", "split_manifest_id": "S-1",
            "sample_unit": "keypoint_observation", "observation_count": 2,
            "sample_set_digest": "a" * 64,
            "reference": {"type": "human_verified_2d", "version": "REF-1",
                          "artifact_id": None},
        }
        self.assertEqual(validate_metric_observation_set_link(
            metric_result=result, observation_set=observation_set), [])
        observation_set["sample_set_digest"] = "b" * 64
        self.assertTrue(any("digest mismatch" in error for error in
                            validate_metric_observation_set_link(
                                metric_result=result, observation_set=observation_set)))



class StratificationPairingTests(unittest.TestCase):
    def test_stratification_metadata_is_preserved_and_missing_values_are_explicit(self):
        config = comparison()
        config["stratification"] = {"dimensions": ["acquisition_track"]}
        records = {
            "base": [row("S-01", "right_elbow", 4.0)],
            "candidate-a": [row("S-01", "right_elbow", 3.0)],
            "candidate-b": [row("S-01", "right_elbow", 3.5)],
        }
        result = pair_comparison_observations(
            comparison=config, observation_records_by_arm=records
        )
        self.assertEqual(result["status"], "paired")
        self.assertEqual(
            result["comparisons"][0]["pairs"][0]["stratification"],
            {"acquisition_track": None},
        )

    def test_mismatched_stratification_metadata_invalidates_pair(self):
        config = comparison()
        config["stratification"] = {"dimensions": ["acquisition_track"]}
        base = [dict(row("S-01", "right_elbow", 4.0), acquisition_track="field")]
        candidate = [dict(row("S-01", "right_elbow", 3.0), acquisition_track="laboratory")]
        result = pair_comparison_observations(
            comparison=config,
            observation_records_by_arm={
                "base": base, "candidate-a": candidate,
                "candidate-b": [dict(row("S-01", "right_elbow", 3.5),
                                     acquisition_track="field")],
            },
        )
        self.assertEqual(result["status"], "invalid")
        self.assertTrue(any("mismatched stratification metadata" in error
                            for error in result["errors"]))


class RobustnessStratificationTests(unittest.TestCase):
    def test_blur_and_occlusion_labels_are_preserved_for_paired_samples(self):
        config = comparison()
        config["stratification"] = {
            "dimensions": ["blur_level", "occlusion_level"]
        }
        base = [dict(row("S-01", "right_elbow", 4.0),
                     blur_level="high", occlusion_level="partial")]
        candidate_a = [dict(row("S-01", "right_elbow", 3.0),
                            blur_level="high", occlusion_level="partial")]
        candidate_b = [dict(row("S-01", "right_elbow", 3.5),
                            blur_level="high", occlusion_level="partial")]
        result = pair_comparison_observations(
            comparison=config,
            observation_records_by_arm={
                "base": base, "candidate-a": candidate_a,
                "candidate-b": candidate_b,
            },
        )
        self.assertEqual(result["status"], "paired")
        self.assertEqual(
            result["comparisons"][0]["pairs"][0]["stratification"],
            {"blur_level": "high", "occlusion_level": "partial"},
        )


if __name__ == "__main__":
    unittest.main()



class ComparisonObservationBundleTests(unittest.TestCase):
    def test_comparison_arm_links_result_and_observation_manifest(self):
        from serve_reel.code.common.research_comparison import (
            validate_comparison_observation_bundle,
        )
        result = {
            "artifact_type": "metric_result", "result_id": "MR-1",
            "observation_set_ref": {
                "artifact_id": "OBS-1", "artifact_type": "metric_observation_set",
                "version": "1.0.0"
            },
            "metric_ref": {"metric_id": "M-1", "version": "1.0.0"},
            "baseline_ref": {"baseline_id": "B-1", "version": "1.0.0"},
            "experiment_id": "E-1", "run_id": "R-1", "trial_id": "T-1",
            "dataset_snapshot_id": "D-1", "split_manifest_id": "S-1",
            "evaluated_sample_set": {
                "sample_unit": "keypoint_observation", "sample_count": 1,
                "sample_set_digest": "a" * 64
            },
            "reference": {"type": "human_verified_2d", "version": "REF-1",
                          "artifact_id": None},
        }
        observation_set = {
            "artifact_type": "metric_observation_set", "schema_version": "1.0.0",
            "observation_set_id": "OBS-1",
            "metric_ref": {"metric_id": "M-1", "version": "1.0.0"},
            "baseline_ref": {"baseline_id": "B-1", "version": "1.0.0"},
            "experiment_id": "E-1", "run_id": "R-1", "trial_id": "T-1",
            "dataset_snapshot_id": "D-1", "split_manifest_id": "S-1",
            "sample_unit": "keypoint_observation", "observation_count": 1,
            "sample_set_digest": "a" * 64,
            "reference": {"type": "human_verified_2d", "version": "REF-1",
                          "artifact_id": None},
        }
        plan = {
            "artifact_type": "comparison",
            "metric_ref": {"metric_id": "M-1", "version": "1.0.0"},
            "evaluation_context": {
                "dataset_snapshot_id": "D-1", "split_manifest_ids": ["S-1"]
            },
            "arms": [{
                "arm_id": "A-1", "baseline_ref": {"baseline_id": "B-1", "version": "1.0.0"},
                "run_id": "R-1", "trial_ids": ["T-1"],
                "metric_result_ids": ["MR-1"], "observation_set_ids": ["OBS-1"]
            }]
        }
        self.assertEqual(validate_comparison_observation_bundle(
            comparison=plan, metric_results_by_id={"MR-1": result},
            observation_sets_by_id={"OBS-1": observation_set}
        ), [])
