"""Tests for research assessment artifact builders."""
import copy
import json
import os
import pathlib
import unittest

from serve_reel.code.common.research_assessment import (
    build_dataset_quality_report,
    build_research_report_manifest,
    build_scientific_validation_report,
    evaluate_task_eligibility,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCHEMA_PATH = pathlib.Path(os.environ.get(
    "TENNISLABAI_RESEARCH_ASSESSMENT_SCHEMA",
    "protocol-schema/schema/research_assessment.schema.json",
))


class ResearchAssessmentTests(unittest.TestCase):
    def setUp(self):
        self.target = {"target_type": "record", "target_id": "TEN-001"}

    def test_task_eligibility_is_dimension_specific(self):
        result = evaluate_task_eligibility(
            {
                "2d_pose": ["image", "annotation"],
                "multi_view_3d": ["geometry", "temporal"],
                "racket_speed": ["temporal", "reconstruction"],
            },
            {
                "image": "passed",
                "annotation": "passed_with_limitations",
                "geometry": "failed",
                "temporal": "passed",
                "reconstruction": "not_assessed",
            },
        )
        self.assertEqual(result[0]["status"], "eligible_with_limitations")
        self.assertEqual(result[1]["status"], "ineligible")
        self.assertEqual(result[2]["status"], "not_assessed")

    def test_missing_dimension_is_not_assumed_passed(self):
        result = evaluate_task_eligibility({"3d_pose": ["geometry"]}, {})
        self.assertEqual(result[0]["status"], "not_assessed")

    def test_quality_report_does_not_create_composite_score(self):
        report = build_dataset_quality_report(
            report_id="q-1", target=self.target, assessed_at="2026-12-24T10:00:00Z",
            assessor_mode="automated",
            dimensions=[{"dimension":"temporal","scope":"stream","status":"passed","checks":[]}],
            task_eligibility=evaluate_task_eligibility({"2d_pose":["temporal"]},{"temporal":"passed"}),
        )
        self.assertNotIn("overall_score", report)
        self.assertEqual(report["task_eligibility"][0]["status"], "eligible")

    def test_quality_report_rejects_unknown_status(self):
        with self.assertRaises(ValueError):
            build_dataset_quality_report(
                report_id="q-1", target=self.target, assessed_at="2026-12-24T10:00:00Z",
                assessor_mode="automated",
                dimensions=[{"dimension":"temporal","scope":"stream","status":"excellent","checks":[]}],
                task_eligibility=[],
            )

    def test_validation_cannot_pass_without_reference_standard(self):
        with self.assertRaises(ValueError):
            build_scientific_validation_report(
                validation_id="v-1", target=self.target, validation_scope="3d_pose",
                method={"method_id":"mpjpe","method_version":"1"},
                reference_standard={"kind":"none","description":"No reference","limitations":[]},
                sample={"unit":"record","n":10}, metrics=[],
                decision={"status":"passed","criteria":[]}, created_at="2026-12-24T10:00:00Z",
            )

    def test_validation_rejects_nonfinite_metric(self):
        with self.assertRaises(ValueError):
            build_scientific_validation_report(
                validation_id="v-1", target=self.target, validation_scope="3d_pose",
                method={"method_id":"mpjpe","method_version":"1"},
                reference_standard={"kind":"motion_capture","description":"Reference","limitations":[]},
                sample={"unit":"record","n":10},
                metrics=[{"name":"MPJPE","value":float("nan"),"unit":"mm"}],
                decision={"status":"passed","criteria":[]}, created_at="2026-12-24T10:00:00Z",
            )

    def test_report_manifest_requires_code_commit_and_tracks_provenance(self):
        manifest = build_research_report_manifest(
            report_id="r-1", study_id="s-1", created_at="2026-12-24T10:00:00Z",
            research_question="Does fusion improve pose accuracy?",
            dataset_refs=[{"artifact_id":"ds-v1","artifact_type":"dataset_snapshot"}],
            software={"repository":"MARYAM52Hz/TennisLabAI","commit":"abc123"},
            participant_split_policy="participant-disjoint",
        )
        self.assertEqual(manifest["software"]["commit"], "abc123")
        self.assertEqual(manifest["participant_split_policy"], "participant-disjoint")

    def test_examples_validate_against_protocol_sidecar_schema(self):
        if not SCHEMA_PATH.is_file():
            self.skipTest("Protocol sidecar schema not checked out")
        from jsonschema import Draft202012Validator
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        validator = Draft202012Validator(schema)
        examples_dir = SCHEMA_PATH.parent / "examples"
        for name in (
            "dataset_quality_report.example.json",
            "scientific_validation_report.example.json",
            "research_report_manifest.example.json",
        ):
            example = json.loads((examples_dir / name).read_text(encoding="utf-8"))
            with self.subTest(name=name):
                self.assertEqual(list(validator.iter_errors(example)), [])


if __name__ == "__main__":
    unittest.main()
