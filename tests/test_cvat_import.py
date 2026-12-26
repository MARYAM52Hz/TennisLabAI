"""Tests for deterministic CVAT manifest construction."""
import copy
import hashlib
import json
import unittest

from serve_reel.code.common.cvat_import import build_cvat_import_manifest, git_blob_sha1


PROFILE = {
    "profile_id": "tennislabai_cvat_player_33_v1",
    "version": "1.0.0",
    "source_config_blob_sha1": None,
    "point_count": 33,
    "keypoint_names": [
        "left_elbow", "left_shoulder", "right_shoulder", "right_elbow",
        "left_wrist", "right_wrist", "left_hip", "right_hip",
        "left_knee", "right_knee", "left_ankle", "right_ankle",
        "left_heel", "right_heel", "left_foot_index", "right_foot_index",
        "top_spine", "bottom_spine", "nose", "left_eye_inner", "left_eye",
        "left_eye_outer", "right_eye_inner", "right_eye", "right_eye_outer",
        "left_ear", "right_ear", "mouth_left", "mouth_right",
        "left_index", "left_thumb", "right_index", "right_thumb",
    ],
}
CONFIG = json.dumps([
    {
        "name": "P_player_skeleton",
        "type": "skeleton",
        "sublabels": [{"name": name, "type": "points"} for name in PROFILE["keypoint_names"]],
    }
], sort_keys=True, separators=(",", ":")).encode("utf-8")
PROFILE["source_config_blob_sha1"] = git_blob_sha1(CONFIG)
XML = b'<?xml version="1.0"?><annotations><version>1.1</version></annotations>'

KEYPOINTS_22 = PROFILE["keypoint_names"][:18] + PROFILE["keypoint_names"][-4:]
CONFIG_22 = json.dumps([
    {
        "name": "P_player_skeleton",
        "type": "skeleton",
        "sublabels": [{"name": name, "type": "points"} for name in KEYPOINTS_22],
    }
], sort_keys=True, separators=(",", ":")).encode("utf-8")
PROFILE_22 = {
    **PROFILE,
    "profile_id": "tennislabai_cvat_player_22_operational_v1",
    "point_count": 22,
    "keypoint_names": KEYPOINTS_22,
    "source_config_blob_sha1": git_blob_sha1(CONFIG_22),
}
XML = b'<?xml version="1.0"?><annotations><version>1.1</version></annotations>'
COMMIT = "f260cd25bd6ce99dc35ac26b5b0e7e5e3d280828"


class CVATImportBuilderTests(unittest.TestCase):
    def build(self, **overrides):
        args = {
            "project_id": 12,
            "task_id": 34,
            "cvat_instance_ref": "test-cvat",
            "annotation_export_bytes": XML,
            "task_config_snapshot_bytes": CONFIG,
            "task_config_retrieval_method": "cvat_api_task",
            "registered_config_snapshot_bytes": CONFIG,
            "registered_profile": PROFILE,
            "importer_name": "tennislabai-cvat-importer",
            "importer_version": "0.1.0",
            "importer_source_commit": COMMIT,
            "manifest_id": "test-manifest-001",
        }
        args.update(overrides)
        return build_cvat_import_manifest(**args)

    def test_git_blob_sha1_matches_git_object_format(self):
        expected = hashlib.sha1(
            b"blob " + str(len(CONFIG)).encode("ascii") + b"\0" + CONFIG
        ).hexdigest()
        self.assertEqual(git_blob_sha1(CONFIG), expected)

    def test_accepts_registered_22_point_operational_profile(self):
        manifest = self.build(
            task_config_snapshot_bytes=CONFIG_22,
            registered_config_snapshot_bytes=CONFIG_22,
            registered_profile=PROFILE_22,
        )
        self.assertEqual(
            manifest["annotation_profile"]["profile_id"],
            "tennislabai_cvat_player_22_operational_v1",
        )
        self.assertEqual(
            manifest["annotation_profile"]["registered_config_blob_sha1"],
            PROFILE_22["source_config_blob_sha1"],
        )
        self.assertEqual(
            manifest["annotation_profile"]["task_config_match"],
            "exact_content",
        )

    def test_builds_manifest_and_hashes_exact_payload_bytes(self):
        manifest = self.build(source_media_bytes=b"video bytes")
        self.assertEqual(manifest["annotation_export"]["sha256"], hashlib.sha256(XML).hexdigest())
        self.assertEqual(manifest["task_configuration"]["sha256"], hashlib.sha256(CONFIG).hexdigest())
        self.assertEqual(manifest["source_media"]["sha256"], hashlib.sha256(b"video bytes").hexdigest())
        self.assertEqual(manifest["annotation_profile"]["task_config_match"], "exact_content")
        self.assertEqual(manifest["task_id"], 34)

    def test_records_declared_task_configuration_retrieval_method(self):
        manifest = self.build(
            task_config_retrieval_method="cvat_project_backup",
            task_config_artifact_ref="artifact://project-config/backup-001",
        )
        self.assertEqual(
            manifest["task_configuration"]["retrieval_method"],
            "cvat_project_backup",
        )
        self.assertEqual(
            manifest["task_configuration"]["artifact_ref"],
            "artifact://project-config/backup-001",
        )

    def test_rejects_unsupported_task_configuration_retrieval_method(self):
        with self.assertRaisesRegex(ValueError, "retrieval_method"):
            self.build(task_config_retrieval_method="browser_copy")

    def test_missing_source_media_is_explicit(self):
        self.assertIsNone(self.build()["source_media"]["sha256"])

    def test_rejects_task_config_mismatch(self):
        changed = json.dumps({"labels": []}).encode()
        with self.assertRaisesRegex(ValueError, "does not exactly match"):
            self.build(task_config_snapshot_bytes=changed)

    def test_rejects_reordered_33_point_profile(self):
        changed_config = json.dumps([{
            "name": "P_player_skeleton",
            "type": "skeleton",
            "sublabels": [{"name": name, "type": "points"}
                          for name in reversed(PROFILE["keypoint_names"])],
        }], sort_keys=True, separators=(",", ":")).encode("utf-8")
        with self.assertRaisesRegex(ValueError, "ordered CVAT player keypoints"):
            self.build(
                task_config_snapshot_bytes=changed_config,
                registered_config_snapshot_bytes=changed_config,
                registered_profile={
                    **PROFILE,
                    "source_config_blob_sha1": git_blob_sha1(changed_config),
                },
            )

    def test_rejects_invalid_xml(self):
        with self.assertRaisesRegex(ValueError, "valid CVAT XML"):
            self.build(annotation_export_bytes=b"not xml")

    def test_rejects_wrong_xml_root(self):
        with self.assertRaisesRegex(ValueError, "root must"):
            self.build(annotation_export_bytes=b"<root/>")

    def test_rejects_invalid_task_identity(self):
        with self.assertRaisesRegex(ValueError, "task_id"):
            self.build(task_id=0)

    def test_rejects_duplicate_or_invalid_job_ids(self):
        with self.assertRaisesRegex(ValueError, "job_ids"):
            self.build(job_ids=[1, 1])

    def test_rejects_path_in_export_filename(self):
        with self.assertRaisesRegex(ValueError, "basename"):
            self.build(export_filename="../private/serve.xml")

    def test_rejects_windows_path_in_export_filename(self):
        with self.assertRaisesRegex(ValueError, "basename"):
            self.build(export_filename=r"C:\private\serve.xml")

    def test_rejects_boolean_profile_point_count(self):
        profile = copy.deepcopy(PROFILE_22)
        profile["point_count"] = True
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            self.build(registered_profile=profile)

    def test_rejects_inconsistent_33_point_profile(self):
        profile = copy.deepcopy(PROFILE)
        profile["point_count"] = 22
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            self.build(registered_profile=profile)

    def test_rejects_naive_timestamps(self):
        from datetime import datetime
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            self.build(created_at=datetime(2026, 1, 1))

    def test_rejects_invalid_importer_commit(self):
        with self.assertRaisesRegex(ValueError, "commit SHA"):
            self.build(importer_source_commit="not-a-commit")


if __name__ == "__main__":
    unittest.main()
