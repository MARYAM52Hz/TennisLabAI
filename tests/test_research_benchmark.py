"""Cross-artifact scientific benchmark validation tests."""
import copy
import json
import os
import pathlib
import unittest

from serve_reel.code.common.research_benchmark import validate_benchmark_bundle

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROTOCOL = pathlib.Path(os.environ.get("TENNISLABAI_PROTOCOL_ROOT", "protocol-schema"))


class ResearchBenchmarkTests(unittest.TestCase):
    def setUp(self):
        examples = PROTOCOL / "schema" / "examples"
        load = lambda name: json.loads((examples / name).read_text(encoding="utf-8"))
        self.metric = load("metric.example.json")
        self.baseline = load("baseline.example.json")
        self.comparison = load("comparison.example.json")
        self.comparison["status"] = "computed"
        self.comparison["results"] = [{"reference_arm_id": "vitpose",
                                       "candidate_arm_id": "joint_fusion"}]
        self.comparison["computation"] = {
            "code_repository": "MARYAM52Hz/TennisLabAI",
            "code_commit": "a" * 40,
            "computed_at": "2026-12-25T06:00:00Z",
        }
        self.trials = {}
        self.baselines = {}
        self.metric_results = {}
        self.snapshot = {
            "artifact_type": "dataset_snapshot",
            "dataset_snapshot_id": "DS-SNAPSHOT-001",
            "records": [
                {"record_id": "REC-TRAIN", "group_keys": {
                    "participant_id": "P-TRAIN", "serve_id": "S-TRAIN"}},
                {"record_id": "REC-TEST", "group_keys": {
                    "participant_id": "P-TEST", "serve_id": "S-TEST"}},
            ],
        }
        self.split = {
            "artifact_type": "split_manifest",
            "split_manifest_id": "SPLIT-TEST-001",
            "dataset_snapshot_id": "DS-SNAPSHOT-001",
            "grouping_keys": ["participant_id"],
            "partitions": [
                {"partition_id": "train", "record_ids": ["REC-TRAIN"]},
                {"partition_id": "test", "record_ids": ["REC-TEST"]},
            ],
            "leakage_checks": {"validation_status": "passed", "checks": []},
        }
        self.reference = {
            "reference_id": "ANNOTATION-REV-001",
            "type": "adjudicated_2d",
            "version": "1.0.0",
            "coordinate_space": "original_image_pixels",
            "keypoint_schema_id": self.baseline["output_contract"]["keypoint_schema_id"],
            "supported_quantities": ["keypoint_2d_localization"],
            "adjudication_status": "adjudicated",
            "annotator_count": 2,
            "adjudicator_count": 1,
            "calibration_status": "not_applicable",
            "synchronization_status": "not_applicable",
            "sensor_placement": None,
            "uncertainty_description": "Inter-annotator disagreement assessed.",
            "limitations": [],
        }
        self.reference["qualification_ref"] = {
            "artifact_id": "RSQ-TEST-001", "version": "1.0.0"
        }
        self.reference["qualification_status"] = "qualified"
        self.reference_qualification = load("reference_standard_qualification.example.json")
        self.reference_qualification["qualification_id"] = "RSQ-TEST-001"
        self.reference_qualification["reference_standard"].update({
            "reference_id": "ANNOTATION-REV-001",
            "version": "1.0.0",
            "source_dataset_snapshot_id": "DS-SNAPSHOT-001",
            "keypoint_schema_id": self.baseline["output_contract"]["keypoint_schema_id"],
            "scope": ["keypoints_2d"],
            "supported_quantities": ["keypoint_2d_localization"],
        })
        self.reference_qualification["qualification"]["status"] = "qualified"
        self.reference_qualification["qualification"]["qualified_scope"] = ["keypoints_2d"]
        self.reference_qualification["sampling"]["double_annotated_count"] = 1
        self.reference_qualification["agreement_analysis"].update({
            "status": "completed",
            "measures": [{
                "measure_id": "right_wrist_disagreement",
                "measure_type": "mean_euclidean_distance",
                "method": "paired coordinate distance",
                "estimate": 3.2,
                "unit": "pixel",
                "sample_count": 50,
                "scope": {"view": "side", "joint_or_label": "right_wrist"},
            }],
        })
        self.reference_qualification["adjudication"]["status"] = "completed"
        self.reference_qualification["uncertainty_assessment"].update({
            "status": "assessed",
            "method": "inter_annotator_distribution",
            "description": "Synthetic test fixture only.",
            "per_joint_or_label_reporting": True,
        })
        self.reference_qualification["acceptance_criteria"][0]["outcome"] = "met"
        for arm in self.comparison["arms"]:
            baseline = copy.deepcopy(self.baseline)
            baseline["baseline_id"] = arm["baseline_ref"]["baseline_id"]
            baseline["version"] = arm["baseline_ref"]["version"]
            self.baselines[baseline["baseline_id"] + "@" + baseline["version"]] = baseline
            for index, trial_id in enumerate(arm["trial_ids"]):
                self.trials[trial_id] = {
                    "trial_id": trial_id, "run_id": arm["run_id"],
                    "partition_id": "test", "split_manifest_id": "SPLIT-TEST-001",
                    "condition": {"view": "side", "camera_status": "fixed",
                                  "acquisition_track": "laboratory"},
                }
                result_id = arm["metric_result_ids"][index]
                result = load("metric_result.example.json")
                result.update({
                    "result_id": result_id,
                    "baseline_ref": arm["baseline_ref"],
                    "run_id": arm["run_id"], "trial_id": trial_id,
                    "dataset_snapshot_id": "DS-SNAPSHOT-001",
                    "split_manifest_id": "SPLIT-TEST-001",
                    "status": "computed",
                })
                result["reference"] = {
                    "type": "adjudicated_2d", "version": "1.0.0",
                    "artifact_id": "ANNOTATION-REV-001",
                }
                result["result"].update({
                    "value": 4.0, "valid_count": 10, "excluded_count": 0,
                    "not_evaluated_count": 0,
                })
                result["evaluated_sample_set"]["sample_count"] = 10
                result["computation"]["code_commit"] = "b" * 40
                self.metric_results[result_id] = result
        self.sample_design = {
            "sample_unit": "keypoint_observation",
            "independent_unit": "participant",
            "participant_count": 1,
            "serve_count": 1,
            "observation_count": 10,
            "split_policy": "participant_disjoint",
            "participant_disjoint": True,
            "train_test_overlap_count": 0,
            "minimum_participants_per_stratum": 2,
            "strata": [{"dimensions": {"joint": "right_wrist", "view": "side"},
                        "participant_count": 1, "observation_count": 10,
                        "status": "sparse"}],
        }

    def validate(self):
        return validate_benchmark_bundle(
            comparison=self.comparison, metric=self.metric,
            baselines_by_ref=self.baselines,
            metric_results_by_id=self.metric_results,
            dataset_snapshot=self.snapshot,
            split_manifests_by_id=getattr(
                self, "split_manifests", {"SPLIT-TEST-001": self.split}
            ),
            trials_by_id=self.trials, reference_standard=self.reference,
            reference_qualification=self.reference_qualification,
            sample_design=self.sample_design, validation_id="BVAL-1",
            created_at="2026-12-25T06:00:00Z",
            validator_repository="MARYAM52Hz/TennisLabAI",
            validator_commit="c" * 40,
        )

    def test_valid_bundle_builds_schema_conformant_benchmark_record(self):
        result = self.validate()
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["report"]["decision"]["status"], "passed_with_limitations")
        schema_path = PROTOCOL / "schema" / "benchmark_validation.schema.json"
        if not schema_path.is_file():
            self.skipTest("Protocol benchmark validation schema not checked out")
        from jsonschema import Draft202012Validator
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        errors = list(Draft202012Validator(schema).iter_errors(result["report"]))
        self.assertEqual(errors, [], "\\n".join(error.message for error in errors))

    def test_2d_reference_cannot_validate_3d_metric(self):
        self.metric["input_requirements"]["coordinate_space"] = "world_3d"
        result = self.validate()
        self.assertTrue(any("coordinate space" in e for e in result["errors"]))
        self.assertEqual(result["report"]["decision"]["status"], "failed")

    def test_reference_type_must_be_accepted_by_metric(self):
        self.reference["type"] = "motion_capture_3d"
        result = self.validate()
        self.assertTrue(any("Reference type" in e for e in result["errors"]))

    def test_missing_human_reference_qualification_blocks_benchmark(self):
        result = validate_benchmark_bundle(
            comparison=self.comparison, metric=self.metric,
            baselines_by_ref=self.baselines,
            metric_results_by_id=self.metric_results,
            dataset_snapshot=self.snapshot,
            split_manifests_by_id={"SPLIT-TEST-001": self.split},
            trials_by_id=self.trials, reference_standard=self.reference,
            reference_qualification=None, sample_design=self.sample_design,
            validation_id="BVAL-MISSING-QUAL", created_at="2026-12-25T06:00:00Z",
            validator_repository="MARYAM52Hz/TennisLabAI",
            validator_commit="c" * 40,
        )
        self.assertEqual(result["report"]["decision"]["status"], "pending")
        check = next(c for c in result["report"]["checks"]
                     if c["check_id"] == "reference_qualification")
        self.assertEqual(check["status"], "not_assessed")

    def test_mismatched_reference_qualification_schema_blocks_benchmark(self):
        self.reference_qualification["reference_standard"]["keypoint_schema_id"] = "other_schema"
        result = self.validate()
        check = next(c for c in result["report"]["checks"]
                     if c["check_id"] == "reference_qualification")
        self.assertEqual(check["status"], "failed")
        self.assertEqual(result["report"]["decision"]["status"], "failed")

    def test_not_qualified_reference_blocks_benchmark(self):
        self.reference_qualification["qualification"]["status"] = "not_qualified"
        result = self.validate()
        self.assertEqual(result["report"]["decision"]["status"], "failed")

    def test_qualification_requires_two_distinct_independent_annotators(self):
        self.reference_qualification["annotation_sets"][1]["annotator_id"] = "ANN-01"
        result = self.validate()
        check = next(c for c in result["report"]["checks"]
                     if c["check_id"] == "reference_qualification_integrity")
        self.assertEqual(check["status"], "failed")
        self.assertEqual(result["report"]["decision"]["status"], "failed")

    def test_qualified_with_limitations_reference_yields_qualified_benchmark_limitation(self):
        self.reference_qualification["qualification"]["status"] = "qualified_with_limitations"
        self.reference["qualification_status"] = "qualified_with_limitations"
        result = self.validate()
        check = next(c for c in result["report"]["checks"]
                     if c["check_id"] == "reference_qualification")
        self.assertEqual(check["status"], "warning")
        self.assertEqual(result["report"]["decision"]["status"], "passed_with_limitations")

    def test_baseline_applicability_is_checked_per_trial(self):
        key = next(iter(self.baselines))
        self.baselines[key]["applicability"]["views"] = ["back"]
        result = self.validate()
        self.assertTrue(any("not applicable" in e for e in result["errors"]))

    def test_metric_result_must_pin_the_arm_trial_and_run(self):
        result_id = self.comparison["arms"][0]["metric_result_ids"][0]
        self.metric_results[result_id]["trial_id"] = "UNRELATED-TRIAL"
        result = self.validate()
        self.assertTrue(any("Metric Result linkage" in e for e in result["errors"]))

    def test_participant_overlap_blocks_benchmark(self):
        self.snapshot["records"][1]["group_keys"]["participant_id"] = "P-TRAIN"
        result = self.validate()
        self.assertTrue(any("participant overlap" in e.lower() or "Participant leakage" in e
                            for e in result["errors"]))
        self.assertEqual(result["report"]["decision"]["status"], "failed")

    def test_cross_validation_checks_participant_leakage_within_each_fold(self):
        self.snapshot["records"] = [
            {"record_id": "REC-01", "group_keys": {
                "participant_id": "P-01", "serve_id": "S-01"}},
            {"record_id": "REC-02", "group_keys": {
                "participant_id": "P-02", "serve_id": "S-02"}},
        ]
        fold_one = copy.deepcopy(self.split)
        fold_one["partitions"] = [
            {"partition_id": "train", "record_ids": ["REC-01"]},
            {"partition_id": "test", "record_ids": ["REC-02"]},
        ]
        fold_two = copy.deepcopy(self.split)
        fold_two["split_manifest_id"] = "SPLIT-FOLD-2"
        fold_two["partitions"] = [
            {"partition_id": "train", "record_ids": ["REC-02"]},
            {"partition_id": "test", "record_ids": ["REC-01"]},
        ]
        self.split = fold_one
        self.split_manifests = {
            "SPLIT-TEST-001": fold_one,
            "SPLIT-FOLD-2": fold_two,
        }
        self.comparison["evaluation_context"]["split_manifest_ids"].append("SPLIT-FOLD-2")
        self.sample_design["participant_count"] = 2
        self.sample_design["serve_count"] = 2
        result = self.validate()
        check = next(c for c in result["report"]["checks"]
                     if c["check_id"] == "participant_leakage")
        self.assertEqual(check["status"], "passed")

    def test_split_manifest_must_cover_entire_snapshot(self):
        self.snapshot["records"].append({
            "record_id": "REC-UNASSIGNED",
            "group_keys": {"participant_id": "P-OTHER", "serve_id": "S-OTHER"},
        })
        result = self.validate()
        self.assertEqual(result["report"]["decision"]["status"], "failed")
        check = next(c for c in result["report"]["checks"]
                     if c["check_id"] == "test_partition_integrity")
        self.assertEqual(check["status"], "failed")

    def test_keypoint_benchmark_requires_both_schema_ids(self):
        key = next(iter(self.baselines))
        self.baselines[key]["output_contract"].pop("keypoint_schema_id", None)
        result = self.validate()
        check = next(c for c in result["report"]["checks"]
                     if c["check_id"] == "keypoint_mapping_compatibility")
        self.assertEqual(check["status"], "failed")
        self.assertEqual(result["report"]["decision"]["status"], "failed")

    def test_failed_leakage_check_blocks_benchmark(self):
        self.split["leakage_checks"]["validation_status"] = "failed"
        result = self.validate()
        self.assertEqual(result["report"]["decision"]["status"], "failed")

    def test_missing_reference_uncertainty_is_a_limitation_not_a_pass(self):
        self.reference["uncertainty_description"] = None
        result = self.validate()
        self.assertTrue(any("uncertainty" in w.lower() for w in result["warnings"]))
        self.assertEqual(result["report"]["decision"]["status"], "passed_with_limitations")

    def test_missing_metric_result_is_critical(self):
        self.metric_results.clear()
        result = self.validate()
        self.assertEqual(result["report"]["decision"]["status"], "failed")

    def test_declared_observation_count_must_match_each_arm(self):
        self.sample_design["observation_count"] = 11
        result = self.validate()
        self.assertTrue(any("participant/serve counts" in e.lower()
                            or "participant/serve counts" in e.lower()
                            for e in result["errors"]))
        self.assertEqual(result["report"]["decision"]["status"], "failed")

    def test_pose_benchmark_warns_when_joint_or_view_stratification_is_missing(self):
        self.comparison["stratification"]["dimensions"].remove("joint")
        result = self.validate()
        check = next(c for c in result["report"]["checks"]
                     if c["check_id"] == "joint_view_coverage")
        self.assertEqual(check["status"], "warning")
        self.assertEqual(result["report"]["decision"]["status"], "passed_with_limitations")

    def test_benchmark_warns_when_recording_condition_robustness_is_absent(self):
        self.comparison["stratification"]["dimensions"] = ["joint", "view"]
        result = self.validate()
        check = next(c for c in result["report"]["checks"]
                     if c["check_id"] == "robustness_coverage")
        self.assertEqual(check["status"], "warning")
        self.assertEqual(result["report"]["decision"]["status"], "passed_with_limitations")


if __name__ == "__main__":
    unittest.main()
