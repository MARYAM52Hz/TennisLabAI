"""Tests for the explicit CVAT-to-Canonical-Research-Record adapter."""
import copy
import hashlib
import json
import os
import pathlib
import unittest

import numpy as np

from serve_reel.code.common.canonical_export import build_canonical_record as _build_canonical_record

PROFILE_REF = {
    "profile_id": "tennislabai_cvat_player_33_v1",
    "version": "1.0.0",
    "source_config_ref": "cvat/project/labels.json",
    "source_config_blob_sha1": "bc3f5d3f6c2e44046fdc2a541c50e169eda51083",
    "source_commit": "f260cd25bd6ce99dc35ac26b5b0e7e5e3d280828",
    "point_count": 33,
    "keypoint_names": [
        "left_elbow", "left_shoulder", "right_shoulder", "right_elbow",
        "left_wrist", "right_wrist", "left_hip", "right_hip",
        "left_knee", "right_knee", "left_ankle", "right_ankle",
        "left_heel", "right_heel", "left_foot_index", "right_foot_index",
        "top_spine", "bottom_spine", "nose", "left_eye_inner", "left_eye",
        "left_eye_outer", "right_eye_inner", "right_eye", "right_eye_outer",
        "left_ear", "right_ear", "mouth_left", "mouth_right",
        "left_index", "left_thumb", "right_index", "right_thumb"
    ],
}


KEYPOINTS_22 = PROFILE_REF["keypoint_names"][:18] + PROFILE_REF["keypoint_names"][-4:]
PROFILE_REF_22 = {
    "profile_id": "tennislabai_cvat_player_22_operational_v1",
    "version": "1.0.0",
    "source_config_ref": "cvat/project/labels.webui.operational.22.v1.json",
    "source_config_blob_sha1": "449308093d6be8308c7edbc7f8cf9c1f411fc730",
    "source_commit": "4a21ec4b573b235d63c629177e792f5d6ea7a071",
    "point_count": 22,
    "keypoint_names": KEYPOINTS_22,
}


CVAT_IMPORT_MANIFEST = {
    "manifest_schema_version": "1.0.0",
    "manifest_id": "synthetic-cvat-import-0001",
    "created_at": "2026-01-01T12:00:00Z",
    "source_system": "CVAT",
    "cvat_instance_ref": "example-instance-not-real",
    "project_id": 101,
    "task_id": 202,
    "annotation_export": {
        "format": "CVAT for video 1.1", "sha256": "a" * 64,
        "retrieved_at": "2026-01-01T11:55:00Z"
    },
    "task_configuration": {
        "retrieval_method": "cvat_api_task", "sha256": "b" * 64,
        "retrieved_at": "2026-01-01T11:54:00Z",
        "normalization_version": "cvat-task-config-normalizer/1.0.0"
    },
    "annotation_profile": {
        "profile_id": PROFILE_REF["profile_id"], "version": PROFILE_REF["version"],
        "registered_config_blob_sha1": PROFILE_REF["source_config_blob_sha1"],
        "task_config_match": "normalized_equivalent"
    },
    "importer": {
        "name": "tennislabai-cvat-importer", "version": "0.1.0",
        "source_commit": "f260cd25bd6ce99dc35ac26b5b0e7e5e3d280828"
    }
}


def build_canonical_record(*args, **kwargs):
    kwargs.setdefault("annotation_profile_id", PROFILE_REF["profile_id"])
    kwargs.setdefault("cvat_import_manifest", CVAT_IMPORT_MANIFEST)
    return _build_canonical_record(*args, **kwargs)


CONTEXT = {
    "schema_version": "0.1.0",
    "record_id": "record-001",
    "dataset": {"dataset_id": "pilot", "project": "TennisLabAI", "task": "tennis_serve"},
    "acquisition_session": {
        "session_id": "session-001", "acquisition_mode": "field", "participants": []
    },
    "video_streams": [{
        "stream_id": "video-side-001", "view": "side",
        "camera": {"camera_id": "camera-001", "moving_camera": False},
        "media": {"width_px": 100, "height_px": 80},
        "timing": {
            "timebase": "seconds from decoded presentation timestamps",
            "timestamp_source": "container_pts",
            "variable_frame_rate": False
        }
    }],
    "serve_windows": [{
        "stream_id": "video-side-001", "start_timestamp_s": 0.0, "end_timestamp_s": 0.08
    }],
    "provenance": {
        "record_created_by": "test", "record_created_at": "2026-01-01T00:00:00Z",
        "history": []
    },
    "annotation_profiles": [PROFILE_REF],
    "annotations": [],
    "events": [],
    "phases": []
}


PARSED = {
    "source_format": "CVAT for video 1.1",
    "player_tracks": {
        "7": {
            "track_id": "7", "label": "P_player_skeleton",
            "attributes": {"player_id": "unknown"},
            "keypoints": {"right_elbow": np.array([[0., 0.], [0., 0.], [2., 3.]])},
            "visibility": {"right_elbow": np.array(["visible", "not_annotated", "occluded"], dtype=object)},
            "shape_attributes": {"right_elbow": {
                0: {"keyframe": "1", "z_order": "2"},
                2: {"occluded": "1"}
            }}
        }
    },
    "racket_tracks": {},
    "court_tracks": {
        "60": {
            "track_id": "60", "label": "C_structured_court",
            "attributes": {"court_quality": "review"},
            "keypoints": {"near_baseline_left": np.array([[10., 20.], [11., 21.], [12., 22.]])},
            "visibility": {"near_baseline_left": np.array(["visible", "visible", "visible"], dtype=object)},
            "shape_attributes": {"near_baseline_left": {0: {"keyframe": "1"}}}
        }
    },
    "ball_tracks": {
        "30": {
            "track_id": "30", "label": "B_ball", "attributes": {"blurred": "yes"},
            "ellipses": {2: (30., 40., 3., 4., 0)},
            "visibility": {2: "visible"},
            "shape_attributes": {2: {"rotation": "7", "keyframe": "1"}}
        }
    },
    "face_tracks": {},
    "ball_center_tracks": {
        "32": {
            "track_id": "32", "label": "B_ball_center", "attributes": {},
            "points": {2: [30., 40.]}, "visibility": {2: "visible"},
            "shape_attributes": {2: {"keyframe": "1"}}
        }
    },
    "contact_tracks": [
        {
            "label": "B_contact_racket", "track_id": "40",
            "track_attributes": {}, "frame": 2, "point": [31., 40.],
            "visibility": "visible", "shape_attributes": {"keyframe": "1"}
        },
        {
            "label": "B_contact_ground", "track_id": "41",
            "track_attributes": {}, "frame": 1, "point": [40., 50.],
            "visibility": "occluded", "shape_attributes": {}
        }
    ]
}


class CanonicalExportTests(unittest.TestCase):
    def test_22_point_profile_matches_pinned_protocol_snapshot(self):
        protocol_root = os.environ.get("TENNISLABAI_PROTOCOL_ROOT")
        if not protocol_root:
            self.skipTest("pinned Protocol checkout is not configured")
        config_path = (
            pathlib.Path(protocol_root)
            / "cvat" / "project" / "labels.webui.operational.22.v1.json"
        )
        raw = config_path.read_bytes()
        labels = json.loads(raw)
        player = next(label for label in labels if label["name"] == "P_player_skeleton")
        names = [point["name"] for point in player["sublabels"]]
        self.assertEqual(names, PROFILE_REF_22["keypoint_names"])
        blob = hashlib.sha1(
            b"blob " + str(len(raw)).encode("ascii") + b"\\0" + raw
        ).hexdigest()
        self.assertEqual(blob, PROFILE_REF_22["source_config_blob_sha1"])

    def test_exports_with_user_confirmed_22_point_profile(self):
        context = copy.deepcopy(CONTEXT)
        context["annotation_profiles"] = [PROFILE_REF_22]
        manifest = copy.deepcopy(CVAT_IMPORT_MANIFEST)
        manifest["annotation_profile"] = {
            "profile_id": PROFILE_REF_22["profile_id"],
            "version": PROFILE_REF_22["version"],
            "registered_config_blob_sha1": PROFILE_REF_22["source_config_blob_sha1"],
            "task_config_match": "normalized_equivalent",
        }
        record = _build_canonical_record(
            PARSED, record_context=context, stream_id="video-side-001",
            frame_timestamps_s=[0.0, 0.033, 0.08],
            image_width_px=100, image_height_px=80,
            annotation_profile_id=PROFILE_REF_22["profile_id"],
            cvat_import_manifest=manifest,
        )
        self.assertIn(
            "tennislabai_cvat_player_22_operational_v1",
            {p["profile_id"] for p in context["annotation_profiles"]},
        )
        self.assertTrue(any(
            item.get("object", {}).get("keypoint_name") == "right_elbow"
            for item in record["annotations"]
        ))

    def test_requires_explicit_player_annotation_profile(self):
        with self.assertRaisesRegex(ValueError, "annotation_profile_id is required"):
            _build_canonical_record(
                PARSED, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )

    def test_rejects_mismatched_cvat_profile_config_fingerprint(self):
        with self.assertRaisesRegex(ValueError, "does not match"):
            _build_canonical_record(
                PARSED, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
                annotation_profile_id=PROFILE_REF["profile_id"],
                cvat_import_manifest={
                    **CVAT_IMPORT_MANIFEST,
                    "annotation_profile": {
                        **CVAT_IMPORT_MANIFEST["annotation_profile"],
                        "registered_config_blob_sha1": "0" * 40,
                    },
                },
            )

    def test_requires_verified_cvat_import_manifest(self):
        manifest = copy.deepcopy(CVAT_IMPORT_MANIFEST)
        manifest["annotation_profile"]["task_config_match"] = "unverified"
        with self.assertRaisesRegex(ValueError, "has not been verified"):
            _build_canonical_record(
                PARSED, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
                annotation_profile_id=PROFILE_REF["profile_id"],
                cvat_import_manifest=manifest,
            )

    def test_rejects_manifest_task_id_missing(self):
        manifest = copy.deepcopy(CVAT_IMPORT_MANIFEST)
        del manifest["task_id"]
        with self.assertRaisesRegex(ValueError, "task_id"):
            _build_canonical_record(
                PARSED, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
                annotation_profile_id=PROFILE_REF["profile_id"],
                cvat_import_manifest=manifest,
            )

    def test_rejects_manifest_profile_version_mismatch(self):
        manifest = copy.deepcopy(CVAT_IMPORT_MANIFEST)
        manifest["annotation_profile"]["version"] = "legacy-22"
        with self.assertRaisesRegex(ValueError, "version does not match"):
            _build_canonical_record(
                PARSED, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
                annotation_profile_id=PROFILE_REF["profile_id"],
                cvat_import_manifest=manifest,
            )

    def test_rejects_keypoint_name_outside_registered_profile(self):
        parsed = copy.deepcopy(PARSED)
        parsed["player_tracks"]["7"]["keypoints"]["legacy_22_only_point"] = np.array(
            [[1., 1.], [1., 1.], [1., 1.]]
        )
        with self.assertRaisesRegex(ValueError, "outside annotation profile"):
            build_canonical_record(
                parsed, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )

    def test_rejects_keypoint_order_conflicting_with_registered_profile(self):
        parsed = copy.deepcopy(PARSED)
        parsed["player_tracks"]["7"]["keypoint_order_by_frame"] = {
            0: ["right_elbow", "left_elbow"]
        }
        with self.assertRaisesRegex(ValueError, "order conflicts"):
            build_canonical_record(
                parsed, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )

    def test_allows_sparse_profile_keypoints_without_synthesis(self):
        result = build_canonical_record(
            PARSED, record_context=CONTEXT, stream_id="video-side-001",
            frame_timestamps_s=[0.0, 0.033, 0.08],
            image_width_px=100, image_height_px=80,
        )
        player_names = {
            item["object"]["keypoint_name"] for item in result["annotations"]
            if item["object"]["track_id"] == "7"
        }
        self.assertEqual(player_names, {"right_elbow"})

    def test_rejects_unregistered_player_annotation_profile(self):
        with self.assertRaisesRegex(ValueError, "exactly one"):
            _build_canonical_record(
                PARSED, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
                annotation_profile_id="unregistered-profile",
            )

    def test_exports_observations_without_fabricating_missing_points(self):
        context = copy.deepcopy(CONTEXT)
        result = build_canonical_record(
            PARSED, record_context=context, stream_id="video-side-001",
            frame_timestamps_s=[0.0, 0.033, 0.08],
            image_width_px=100, image_height_px=80,
            participant_id_by_track={"7": "player-001"},
        )
        player_obs = [
            item for item in result["annotations"]
            if item["object"]["track_id"] == "7"
        ]
        self.assertEqual(len(player_obs), 2)
        self.assertEqual(player_obs[0]["geometry"]["data"], {"x": 0.0, "y": 0.0})
        self.assertEqual(player_obs[0]["timestamp_s"], 0.0)
        self.assertEqual(player_obs[1]["timestamp_s"], 0.08)
        self.assertEqual(player_obs[1]["visibility"], "occluded")
        self.assertEqual(player_obs[0]["object"]["participant_id"], "player-001")
        self.assertEqual(player_obs[0]["source"]["kind"], "imported")
        self.assertEqual(player_obs[0]["review_status"], "unreviewed")
        self.assertEqual(player_obs[0]["source_metadata"]["track_attributes"]["player_id"], "unknown")
        self.assertEqual(player_obs[0]["source_metadata"]["shape_attributes"]["z_order"], "2")
        self.assertEqual(context, CONTEXT)  # input context is not mutated

    def test_exports_contact_event_only_when_contact_point_is_visible(self):
        result = build_canonical_record(
            PARSED, record_context=CONTEXT, stream_id="video-side-001",
            frame_timestamps_s=[0.0, 0.033, 0.08],
            image_width_px=100, image_height_px=80,
        )
        self.assertEqual(len(result["events"]), 1)
        event = result["events"][0]
        self.assertEqual(event["event_type"], "racket_ball_contact")
        self.assertEqual(event["timestamp_s"], 0.08)
        self.assertEqual(event["source"]["kind"], "imported")
        self.assertEqual(len(event["evidence_observation_ids"]), 1)
        contact_observation = next(
            item for item in result["annotations"]
            if item["object"]["track_id"] == "40"
        )
        self.assertEqual(
            contact_observation["source_metadata"]["shape_attributes"]["keyframe"], "1"
        )

    def test_preserves_ellipse_and_ball_center_as_distinct_observations(self):
        result = build_canonical_record(
            PARSED, record_context=CONTEXT, stream_id="video-side-001",
            frame_timestamps_s=[0.0, 0.033, 0.08],
            image_width_px=100, image_height_px=80,
        )
        ball_items = [item for item in result["annotations"] if item["object"]["category"] == "ball"]
        self.assertEqual(len(ball_items), 2)
        ellipse = next(item for item in ball_items if item["geometry"]["type"] == "ellipse")
        center = next(item for item in ball_items if item["geometry"]["type"] == "point")
        self.assertEqual(ellipse["geometry"]["data"]["rotation"], 7.0)
        self.assertEqual(center["object"]["keypoint_name"], "center")

    def test_uses_declared_total_video_frames_for_sparse_tracks(self):
        parsed = {
            "source_format": "CVAT for video 1.1",
            "total_frames": 5,
            "player_tracks": {},
            "racket_tracks": {},
            "court_tracks": {},
            "ball_tracks": {
                "30": {
                    "track_id": "30", "label": "B_ball", "attributes": {},
                    "ellipses": {2: (30., 40., 3., 4., 0)},
                    "visibility": {2: "visible"},
                    "shape_attributes": {},
                }
            },
            "face_tracks": {},
            "ball_center_tracks": {},
            "contact_tracks": [],
            "frame_tags": [],
        }
        timestamps = [0.0, 0.1, 0.2, 0.3, 0.4]
        result = build_canonical_record(
            parsed, record_context=CONTEXT, stream_id="video-side-001",
            frame_timestamps_s=timestamps,
            image_width_px=100, image_height_px=80,
        )
        self.assertEqual(result["annotations"][0]["timestamp_s"], 0.2)

        parsed["total_frames"] = 2
        with self.assertRaisesRegex(ValueError, "beyond declared total_frames"):
            build_canonical_record(
                parsed, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=timestamps,
                image_width_px=100, image_height_px=80,
            )

    def test_rejects_missing_or_nonmonotonic_timestamps(self):
        with self.assertRaisesRegex(ValueError, "one timestamp per parser frame"):
            build_canonical_record(
                PARSED, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033], image_width_px=100, image_height_px=80,
            )
        with self.assertRaisesRegex(ValueError, "monotonically"):
            build_canonical_record(
                PARSED, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.08, 0.033],
                image_width_px=100, image_height_px=80,
            )

    def test_rejects_unmapped_frame_tags_instead_of_silently_dropping_them(self):
        parsed = copy.deepcopy(PARSED)
        parsed["frame_tags"] = [{
            "label": "E_serve_stage", "frame": 1,
            "attributes": {"stage": "loading", "player_id": "2"}
        }]
        with self.assertRaisesRegex(ValueError, "Legacy E_serve_stage"):
            build_canonical_record(
                parsed, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )

    def test_maps_explicit_phase_boundary_pairs_to_half_open_intervals(self):
        parsed = copy.deepcopy(PARSED)
        parsed["player_tracks"]["7"]["attributes"]["player_id"] = "2"
        parsed["frame_tags"] = [
            {"label": "E_serve_phase_start", "frame": 0,
             "attributes": {"phase_type": "loading", "player_id": "2"}},
            {"label": "E_serve_phase_end", "frame": 2,
             "attributes": {"phase_type": "loading", "player_id": "2"}},
        ]
        result = build_canonical_record(
            parsed, record_context=CONTEXT, stream_id="video-side-001",
            frame_timestamps_s=[0.0, 0.033, 0.08],
            image_width_px=100, image_height_px=80,
            participant_id_by_track={"7": "player-001"},
        )
        self.assertEqual(len(result["phases"]), 1)
        phase = result["phases"][0]
        self.assertEqual(phase["phase_type"], "loading")
        self.assertEqual(phase["start_timestamp_s"], 0.0)
        self.assertEqual(phase["end_timestamp_s"], 0.08)
        self.assertEqual(phase["source"]["kind"], "imported")
        self.assertEqual(phase["participant_id"], "player-001")

    def test_rejects_unmatched_duplicate_legacy_and_invalid_phase_boundaries(self):
        base = copy.deepcopy(PARSED)
        base["frame_tags"] = [{
            "label": "E_serve_phase_start", "frame": 0,
            "attributes": {"phase_type": "loading", "player_id": "2"}
        }]
        with self.assertRaisesRegex(ValueError, "Unmatched phase boundary"):
            build_canonical_record(
                base, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )

        duplicate = copy.deepcopy(base)
        duplicate["frame_tags"].append(copy.deepcopy(duplicate["frame_tags"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate start boundary"):
            build_canonical_record(
                duplicate, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )

        legacy = copy.deepcopy(base)
        legacy["frame_tags"] = [{
            "label": "E_serve_stage", "frame": 0,
            "attributes": {"stage": "loading", "player_id": "2"}
        }]
        with self.assertRaisesRegex(ValueError, "Legacy E_serve_stage"):
            build_canonical_record(
                legacy, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )

        unknown = copy.deepcopy(base)
        unknown["frame_tags"][0]["attributes"]["phase_type"] = "unknown"
        unknown["frame_tags"].append({
            "label": "E_serve_phase_end", "frame": 2,
            "attributes": {"phase_type": "unknown", "player_id": "2"}
        })
        with self.assertRaisesRegex(ValueError, "requires a supported phase_type"):
            build_canonical_record(
                unknown, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )

    def test_rejects_phase_export_without_explicit_participant_mapping(self):
        parsed = copy.deepcopy(PARSED)
        parsed["player_tracks"]["7"]["attributes"]["player_id"] = "2"
        parsed["frame_tags"] = [
            {"label": "E_serve_phase_start", "frame": 0,
             "attributes": {"phase_type": "loading", "player_id": "2"}},
            {"label": "E_serve_phase_end", "frame": 2,
             "attributes": {"phase_type": "loading", "player_id": "2"}},
        ]
        with self.assertRaisesRegex(ValueError, "No explicit participant_id_by_track"):
            build_canonical_record(
                parsed, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )

    def test_rejects_phase_export_when_player_id_is_unknown(self):
        parsed = copy.deepcopy(PARSED)
        parsed["frame_tags"] = [
            {"label": "E_serve_phase_start", "frame": 0,
             "attributes": {"phase_type": "loading", "player_id": "unknown"}},
            {"label": "E_serve_phase_end", "frame": 2,
             "attributes": {"phase_type": "loading", "player_id": "unknown"}},
        ]
        with self.assertRaisesRegex(ValueError, "requires a known player_id"):
            build_canonical_record(
                parsed, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )

    def test_rejects_overlapping_or_out_of_order_phase_intervals(self):
        parsed = copy.deepcopy(PARSED)
        parsed["frame_tags"] = [
            {"label": "E_serve_phase_start", "frame": 0,
             "attributes": {"phase_type": "loading", "player_id": "2"}},
            {"label": "E_serve_phase_end", "frame": 2,
             "attributes": {"phase_type": "loading", "player_id": "2"}},
            {"label": "E_serve_phase_start", "frame": 1,
             "attributes": {"phase_type": "cocking", "player_id": "2"}},
            {"label": "E_serve_phase_end", "frame": 2,
             "attributes": {"phase_type": "cocking", "player_id": "2"}},
        ]
        with self.assertRaisesRegex(ValueError, "overlap"):
            build_canonical_record(
                parsed, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )

        out_of_order = copy.deepcopy(PARSED)
        out_of_order["frame_tags"] = [
            {"label": "E_serve_phase_start", "frame": 0,
             "attributes": {"phase_type": "loading", "player_id": "2"}},
            {"label": "E_serve_phase_end", "frame": 1,
             "attributes": {"phase_type": "loading", "player_id": "2"}},
            {"label": "E_serve_phase_start", "frame": 1,
             "attributes": {"phase_type": "release", "player_id": "2"}},
            {"label": "E_serve_phase_end", "frame": 2,
             "attributes": {"phase_type": "release", "player_id": "2"}},
        ]
        with self.assertRaisesRegex(ValueError, "declared phase order"):
            build_canonical_record(
                out_of_order, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )

    def test_maps_racket_contact_actor_through_explicit_player_track_mapping(self):
        parsed = copy.deepcopy(PARSED)
        parsed["player_tracks"]["7"]["attributes"]["player_id"] = "1"
        parsed["contact_tracks"][0]["track_attributes"]["player_id"] = "1"
        result = build_canonical_record(
            parsed, record_context=CONTEXT, stream_id="video-side-001",
            frame_timestamps_s=[0.0, 0.033, 0.08],
            image_width_px=100, image_height_px=80,
            participant_id_by_track={"7": "player-001"},
        )
        event = next(item for item in result["events"]
                     if item["event_type"] == "racket_ball_contact")
        self.assertEqual(event["participant_id"], "player-001")

    def test_rejects_known_contact_player_without_explicit_participant_mapping(self):
        parsed = copy.deepcopy(PARSED)
        parsed["player_tracks"]["7"]["attributes"]["player_id"] = "1"
        parsed["contact_tracks"][0]["track_attributes"]["player_id"] = "1"
        with self.assertRaisesRegex(ValueError, "No explicit participant_id_by_track"):
            build_canonical_record(
                parsed, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )

    def test_ignores_unknown_default_serve_context_attributes(self):
        parsed = copy.deepcopy(PARSED)
        parsed["contact_tracks"][0]["track_attributes"] = {
            "stroke_type": "unknown", "spin": "unknown"
        }
        context = copy.deepcopy(CONTEXT)
        context["serve_context"] = {"serve_type": "slice", "spin": "topspin"}
        result = build_canonical_record(
            parsed, record_context=context, stream_id="video-side-001",
            frame_timestamps_s=[0.0, 0.033, 0.08],
            image_width_px=100, image_height_px=80,
        )
        self.assertEqual(result["serve_context"]["serve_type"], "slice")
        self.assertEqual(result["serve_context"]["spin"], "topspin")

    def test_occluded_racket_contact_does_not_set_serve_context(self):
        parsed = copy.deepcopy(PARSED)
        parsed["contact_tracks"][0]["visibility"] = "occluded"
        parsed["contact_tracks"][0]["track_attributes"] = {
            "stroke_type": "serve_slice",
            "spin": "topspin",
        }
        result = build_canonical_record(
            parsed, record_context=CONTEXT, stream_id="video-side-001",
            frame_timestamps_s=[0.0, 0.033, 0.08],
            image_width_px=100, image_height_px=80,
        )
        self.assertNotIn("serve_context", result)
        # The occluded contact remains available as an unconfirmed observation.
        self.assertTrue(any(
            item["source_metadata"]["label"] == "B_contact_racket"
            and item["visibility"] == "occluded"
            for item in result["annotations"]
        ))

    def test_maps_explicit_serve_type_and_spin_from_racket_contact(self):
        parsed = copy.deepcopy(PARSED)
        parsed["contact_tracks"][0]["track_attributes"] = {
            "stroke_type": "serve_slice",
            "spin": "topspin",
            "grip_type": "Continental",
        }
        result = build_canonical_record(
            parsed, record_context=CONTEXT, stream_id="video-side-001",
            frame_timestamps_s=[0.0, 0.033, 0.08],
            image_width_px=100, image_height_px=80,
        )
        self.assertEqual(result["serve_context"]["serve_type"], "slice")
        self.assertEqual(result["serve_context"]["spin"], "topspin")
        self.assertEqual(result["serve_context"]["source"]["kind"], "imported")
        # Unmapped source attributes remain available on the contact observation.
        contact = next(
            item for item in result["annotations"]
            if item["source_metadata"]["label"] == "B_contact_racket"
        )
        self.assertEqual(
            contact["source_metadata"]["track_attributes"]["grip_type"],
            "Continental",
        )

    def test_rejects_conflicting_serve_type_across_contact_tracks(self):
        parsed = copy.deepcopy(PARSED)
        second = copy.deepcopy(parsed["contact_tracks"][0])
        second["track_id"] = "42"
        second["track_attributes"] = {"stroke_type": "serve_flat"}
        parsed["contact_tracks"][0]["track_attributes"] = {"stroke_type": "serve_slice"}
        parsed["contact_tracks"].append(second)
        with self.assertRaisesRegex(ValueError, "Conflicting CVAT.*stroke_type"):
            build_canonical_record(
                parsed, record_context=CONTEXT, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )

    def test_rejects_conflict_with_caller_supplied_serve_context(self):
        parsed = copy.deepcopy(PARSED)
        parsed["contact_tracks"][0]["track_attributes"] = {"stroke_type": "serve_slice"}
        context = copy.deepcopy(CONTEXT)
        context["serve_context"] = {"serve_type": "kick"}
        with self.assertRaisesRegex(ValueError, "serve_context.serve_type conflicts"):
            build_canonical_record(
                parsed, record_context=context, stream_id="video-side-001",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )

    def test_rejects_non_finite_point_coordinates(self):
        from serve_reel.code.common.canonical_export import _point_geometry
        with self.assertRaisesRegex(ValueError, "finite"):
            _point_geometry((float("nan"), 2.0), 100, 80)

    def test_rejects_non_finite_ellipse_geometry(self):
        from serve_reel.code.common.canonical_export import _ellipse_geometry
        with self.assertRaisesRegex(ValueError, "finite"):
            _ellipse_geometry((1.0, float("inf"), 2.0, 3.0), 100, 80, {})

    def test_rejects_unknown_stream(self):
        with self.assertRaisesRegex(ValueError, "stream_id"):
            build_canonical_record(
                PARSED, record_context=CONTEXT, stream_id="missing-stream",
                frame_timestamps_s=[0.0, 0.033, 0.08],
                image_width_px=100, image_height_px=80,
            )


if __name__ == "__main__":
    unittest.main()
