"""Tests for cross-artifact research experiment validation."""
import copy
import json
import os
import pathlib
import unittest

from serve_reel.code.common.research_experiments import (
    validate_experiment_bundle,
    validate_run_transition,
)

PROTOCOL_ROOT = pathlib.Path(os.environ.get(
    "TENNISLABAI_PROTOCOL_ROOT", "protocol-schema"
))
EXAMPLES = PROTOCOL_ROOT / "schema" / "examples"


def load_example(name):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


class ResearchExperimentValidationTests(unittest.TestCase):
    def setUp(self):
        self.experiment = load_example("experiment.example.json")
        self.protocol = load_example("experiment_protocol.example.json")
        self.snapshot = load_example("dataset_snapshot.example.json")
        self.split = load_example("split_manifest.example.json")
        self.run = load_example("run.example.json")
        self.trial = load_example("trial.example.json")

    def validate(self, splits=None, trials=None):
        return validate_experiment_bundle(
            experiment=self.experiment,
            protocol=self.protocol,
            snapshot=self.snapshot,
            split_manifests=splits if splits is not None else [self.split],
            run=self.run,
            trials=trials if trials is not None else [self.trial],
        )

    def test_examples_form_a_valid_bundle(self):
        self.assertEqual(self.validate(), [])

    def test_protocol_examples_validate_against_pinned_schema(self):
        schema_path = PROTOCOL_ROOT / "schema" / "research_experiment.schema.json"
        if not schema_path.is_file():
            self.skipTest("Protocol experiment schema not checked out")
        from jsonschema import Draft202012Validator
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        validator = Draft202012Validator(schema)
        for name in (
            "experiment.example.json",
            "experiment_protocol.example.json",
            "dataset_snapshot.example.json",
            "split_manifest.example.json",
            "run.example.json",
            "trial.example.json",
        ):
            candidate = load_example(name)
            with self.subTest(name=name):
                self.assertEqual(list(validator.iter_errors(candidate)), [])

    def test_rejects_run_with_wrong_protocol_version(self):
        self.run["protocol_version"] = "9.9.9"
        self.assertTrue(any("protocol_version" in e for e in self.validate()))

    def test_rejects_split_record_not_in_snapshot(self):
        self.split["partitions"][0]["record_ids"].append("NOT-IN-SNAPSHOT")
        self.assertTrue(any("outside snapshot" in e for e in self.validate()))

    def test_rejects_missing_snapshot_record_from_split(self):
        self.split["partitions"][0]["record_ids"].remove("RECORD-001")
        self.assertTrue(any("does not cover all" in e for e in self.validate()))

    def test_rejects_participant_leakage(self):
        self.snapshot["records"][1]["group_keys"]["participant_id"] = "PSEUDO-P001"
        self.split["grouping_keys"] = ["participant_id"]
        self.assertTrue(any("group leakage" in e for e in self.validate()))

    def test_rejects_side_and_back_serve_leakage_when_serve_is_grouped(self):
        self.snapshot["records"][1]["group_keys"]["serve_id"] = "SERVE-001"
        self.split["grouping_keys"] = ["serve_id"]
        self.assertTrue(any("group leakage" in e for e in self.validate()))

    def test_frozen_protocol_requires_locked_analysis_plan(self):
        self.protocol["preregistration"]["analysis_plan_locked"] = False
        self.assertTrue(any("analysis_plan_locked" in e for e in self.validate()))

    def test_test_access_before_freeze_compromises_confirmatory_bundle(self):
        self.protocol["preregistration"]["test_results_accessed_before_freeze"] = True
        self.assertTrue(any("confirmatory status" in e for e in self.validate()))

    def test_completed_run_requires_outputs_and_timestamps(self):
        self.run["status"] = "completed"
        self.run["outputs"] = []
        self.run["started_at"] = None
        self.run["completed_at"] = None
        self.assertTrue(any("completed Run" in e for e in self.validate()))

    def test_trial_must_belong_to_run(self):
        self.trial["run_id"] = "OTHER-RUN"
        self.assertTrue(any("different Run" in e for e in self.validate()))

    def test_trial_must_reference_a_supplied_split_manifest(self):
        self.trial["split_manifest_id"] = "UNKNOWN-SPLIT"
        self.assertTrue(any("unavailable Split Manifest" in e for e in self.validate()))

    def test_multiple_fold_specific_splits_bind_to_distinct_trials(self):
        split_a = copy.deepcopy(self.split)
        split_b = copy.deepcopy(self.split)
        split_a["split_strategy"] = "cross_validation"
        split_a["fold_id"] = "fold_01"
        split_b["split_manifest_id"] = "SPLIT-002"
        split_b["split_strategy"] = "cross_validation"
        split_b["fold_id"] = "fold_02"
        split_b["partitions"] = [
            {"partition_id": "train", "record_ids": ["RECORD-002"]},
            {"partition_id": "test", "record_ids": ["RECORD-001"]},
        ]
        self.run["split_manifest_ids"] = ["SPLIT-001", "SPLIT-002"]
        trial_b = copy.deepcopy(self.trial)
        trial_b["trial_id"] = "TRIAL-002"
        trial_b["trial_index"] = 2
        trial_b["fold_id"] = "fold_02"
        trial_b["split_manifest_id"] = "SPLIT-002"
        self.run["trial_ids"] = ["TRIAL-001", "TRIAL-002"]
        self.trial["fold_id"] = "fold_01"
        errors = self.validate(splits=[split_a, split_b], trials=[self.trial, trial_b])
        self.assertEqual(errors, [])

    def test_rejects_trial_fold_mismatch(self):
        self.split["split_strategy"] = "cross_validation"
        self.split["fold_id"] = "fold_01"
        self.trial["fold_id"] = "fold_02"
        self.assertTrue(any("fold_id does not match" in e for e in self.validate()))

    def test_run_state_machine_rejects_terminal_reopen(self):
        with self.assertRaises(ValueError):
            validate_run_transition("completed", "running")

    def test_run_state_machine_allows_retry_queue(self):
        self.assertTrue(validate_run_transition("retry_wait", "queued"))


if __name__ == "__main__":
    unittest.main()
