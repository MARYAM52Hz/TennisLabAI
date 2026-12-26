"""Regression tests for the loss-aware CVAT XML parser."""
import os
import pathlib
import tempfile
import unittest

from serve_reel.code.common.parse import parse_cvat_xml
from serve_reel.code.common.prepare import transform_labels
import numpy as np


FIXTURE = """<?xml version="1.0"?>
<annotations>
  <tag label="E_serve_stage" frame="0" source="manual" group="5">
    <attribute name="player_id">2</attribute>
    <attribute name="stage">start</attribute>
  </tag>
  <tag label="E_serve_stage" frame="1" source="manual">
    <attribute name="player_id">2</attribute>
    <attribute name="stage">loading</attribute>
  </tag>
  <tag label="E_serve_phase_start" frame="0" source="manual">
    <attribute name="player_id">2</attribute>
    <attribute name="phase_type">loading</attribute>
  </tag>
  <tag label="E_serve_phase_end" frame="2" source="manual">
    <attribute name="player_id">2</attribute>
    <attribute name="phase_type">loading</attribute>
  </tag>
  <track id="10" label="P_player_skeleton">
    <attribute name="player_id">2</attribute>
    <skeleton frame="0">
      <points label="right_elbow" points="0,0" outside="0" occluded="0" keyframe="1" z_order="3"/>
      <points label="left_elbow" points="12,14" outside="0" occluded="1"/>
    </skeleton>
    <skeleton frame="1">
      <points label="right_elbow" points="0,0" outside="1" occluded="0"/>
    </skeleton>
  </track>
  <track id="11" label="P_player_skeleton">
    <attribute name="player_id">1</attribute>
    <skeleton frame="0">
      <points label="right_elbow" points="90,90" outside="0" occluded="0"/>
    </skeleton>
  </track>
  <track id="20" label="R_racket_skeleton">
    <skeleton frame="0">
      <points label="handle_top" points="20,30" outside="0" occluded="0"/>
    </skeleton>
  </track>
  <track id="30" label="B_ball">
    <ellipse frame="0" cx="30" cy="40" rx="3" ry="4" outside="0" occluded="0" rotation="7" keyframe="1"/>
  </track>
  <track id="31" label="B_ball">
    <ellipse frame="0" cx="80" cy="90" rx="3" ry="4" outside="0" occluded="0"/>
  </track>
  <track id="32" label="B_ball_center">
    <points frame="0" points="30,40" outside="0" occluded="0"/>
  </track>
  <track id="33" label="B_ball_center">
    <points frame="1" points="35,45" outside="0" occluded="1"/>
  </track>
  <track id="40" label="B_contact_racket">
    <points frame="0" points="31,40" outside="0" occluded="0" keyframe="1"/>
  </track>
  <track id="60" label="C_structured_court">
    <attribute name="court_quality">review</attribute>
    <skeleton frame="0">
      <points label="near_baseline_left" points="1,2" outside="0" occluded="0" keyframe="1"/>
    </skeleton>
    <skeleton frame="2">
      <points label="near_baseline_left" points="3,4" outside="0" occluded="1" keyframe="1"/>
    </skeleton>
  </track>
  <track id="50" label="R_racket_face">
    <ellipse frame="0" cx="20" cy="25" rx="5" ry="8" rotation="12" outside="0" occluded="1"/>
  </track>
</annotations>
"""


class CvatParserTests(unittest.TestCase):
    def parse_fixture(self, xml_text=FIXTURE, total_frames=3):
        handle, path = tempfile.mkstemp(suffix=".xml")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                stream.write(xml_text)
            return parse_cvat_xml(path, total_frames)
        finally:
            if os.path.exists(path):
                os.unlink(path)

    def test_preserves_frame_level_tags_and_attributes(self):
        result = self.parse_fixture()
        self.assertEqual(result["total_frames"], 3)
        self.assertEqual(len(result["frame_tags"]), 4)
        first = result["frame_tags"][0]
        self.assertEqual(first["label"], "E_serve_stage")
        self.assertEqual(first["frame"], 0)
        self.assertEqual(first["source"], "manual")
        self.assertEqual(first["group"], "5")
        self.assertEqual(first["attributes"], {"player_id": "2", "stage": "start"})
        self.assertEqual(result["frame_tags"][1]["attributes"]["stage"], "loading")
        self.assertEqual(result["frame_tags"][2]["label"], "E_serve_phase_start")
        self.assertEqual(result["frame_tags"][2]["attributes"]["phase_type"], "loading")
        self.assertEqual(result["frame_tags"][3]["label"], "E_serve_phase_end")
        self.assertEqual(result["frame_tags"][3]["frame"], 2)

    def test_rejects_out_of_range_frame_tag(self):
        xml = FIXTURE.replace('label="E_serve_stage" frame="1"', 'label="E_serve_stage" frame="3"', 1)
        with self.assertRaisesRegex(ValueError, "frame tag.*outside"):
            self.parse_fixture(xml, total_frames=3)

    def test_preserves_visible_occluded_outside_and_unannotated(self):
        result = self.parse_fixture()
        status = result["skel_status"]["right_elbow"]
        self.assertEqual(status[0], "visible")
        self.assertEqual(status[1], "outside")
        self.assertEqual(status[2], "not_annotated")
        self.assertEqual(result["skel"]["right_elbow"][0].tolist(), [0.0, 0.0])
        self.assertEqual(result["skel_status"]["left_elbow"][0], "occluded")

    def test_preserves_player_keypoint_order_per_frame(self):
        result = self.parse_fixture()
        player = result["player_tracks"]["10"]
        self.assertEqual(
            player["keypoint_order_by_frame"][0],
            ["right_elbow", "left_elbow"],
        )

    def test_rejects_duplicate_player_keypoint_in_one_skeleton(self):
        xml = FIXTURE.replace(
            '<points label="left_elbow" points="12,14" outside="0" occluded="1"/>',
            '<points label="right_elbow" points="12,14" outside="0" occluded="1"/>',
        )
        with self.assertRaisesRegex(ValueError, "Duplicate player skeleton point"):
            self.parse_fixture(xml)

    def test_rejects_non_finite_player_keypoint_coordinates(self):
        xml = FIXTURE.replace(
            'label="right_elbow" points="0,0" outside="0" occluded="0"',
            'label="right_elbow" points="nan,0" outside="0" occluded="0"',
            1,
        )
        with self.assertRaisesRegex(ValueError, "must be finite"):
            self.parse_fixture(xml)

    def test_keeps_player_track_identity_and_attributes(self):
        result = self.parse_fixture()
        self.assertEqual(set(result["player_tracks"]), {"10", "11"})
        self.assertEqual(result["player_tracks"]["10"]["attributes"]["player_id"], "2")
        self.assertEqual(result["player_tracks"]["11"]["keypoints"]["right_elbow"][0].tolist(), [90.0, 90.0])
        # Legacy single-player arrays intentionally expose the first track only.
        self.assertEqual(result["skel"]["right_elbow"][0].tolist(), [0.0, 0.0])

    def test_preserves_ball_center_and_selects_contact_associated_ball(self):
        result = self.parse_fixture()
        self.assertEqual(result["ballc"][0], [30.0, 40.0])
        self.assertEqual(set(result["ball_tracks"]), {"30", "31"})
        self.assertEqual(result["ball"][0][:2], (30.0, 40.0))

    def test_occluded_contact_does_not_drive_legacy_ball_track_selection(self):
        xml = FIXTURE.replace(
            'points frame="0" points="31,40" outside="0" occluded="0" keyframe="1"/>',
            'points frame="0" points="80,90" outside="0" occluded="1" keyframe="1"/>',
        )
        result = self.parse_fixture(xml)
        # Preserve the occluded point for audit, but do not use its estimated
        # location as evidence for selecting the ball track.
        self.assertEqual(len(result["contacts"]), 1)
        self.assertEqual(result["contact_status"][0]["visibility"], "occluded")
        self.assertEqual(result["visible_contacts"], [])
        self.assertEqual(result["ball"][0][:2], (30.0, 40.0))

    def test_preserves_all_ball_center_and_contact_tracks(self):
        result = self.parse_fixture()
        self.assertEqual(set(result["ball_center_tracks"]), {"32", "33"})
        self.assertEqual(result["ball_center_tracks"]["33"]["points"][1], [35.0, 45.0])
        self.assertEqual(result["ball_center_tracks"]["33"]["visibility"][1], "occluded")
        self.assertEqual(len(result["contact_tracks"]), 1)
        self.assertEqual(result["contact_tracks"][0]["track_id"], "40")
        self.assertEqual(result["contact_tracks"][0]["shape_attributes"]["keyframe"], "1")

    def test_preserves_occluded_face_and_contact_status(self):
        result = self.parse_fixture()
        self.assertEqual(result["face_status"][0], "occluded")
        self.assertEqual(result["contact_status"][0]["visibility"], "visible")
        self.assertEqual(result["contact_status"][0]["track_id"], "40")

    def test_preserves_raw_shape_attributes_and_temporal_court_tracks(self):
        result = self.parse_fixture()
        player = result["player_tracks"]["10"]
        self.assertEqual(player["shape_attributes"]["right_elbow"][0]["keyframe"], "1")
        self.assertEqual(player["shape_attributes"]["right_elbow"][0]["z_order"], "3")
        self.assertEqual(result["ball_tracks"]["30"]["shape_attributes"][0]["rotation"], "7")
        court = result["court_tracks"]["60"]
        self.assertEqual(court["attributes"]["court_quality"], "review")
        self.assertEqual(court["keypoints"]["near_baseline_left"][0].tolist(), [1.0, 2.0])
        self.assertEqual(court["keypoints"]["near_baseline_left"][2].tolist(), [3.0, 4.0])
        self.assertEqual(court["visibility"]["near_baseline_left"][2], "occluded")
        self.assertEqual(court["shape_attributes"]["near_baseline_left"][2]["keyframe"], "1")
        # The legacy court view remains intentionally frame-0 based.
        self.assertEqual(result["court"]["near_baseline_left"].tolist(), [1.0, 2.0])

    def test_real_cvat_export_preserves_all_22_player_keypoints(self):
        sample = (
            pathlib.Path(__file__).resolve().parents[1]
            / "serve_reel" / "examples" / "IMG_7122_side_annotations.xml"
        )
        result = parse_cvat_xml(str(sample), total_frames=276)
        self.assertEqual(len(result["player_tracks"]), 1)
        keypoints = result["player_tracks"][next(iter(result["player_tracks"]))]["keypoints"]
        self.assertEqual(len(keypoints), 22)
        self.assertNotIn("nose", keypoints)
        self.assertIn("left_index", keypoints)
        self.assertIn("right_thumb", keypoints)
        self.assertIn("top_spine", keypoints)
        self.assertIn("bottom_spine", keypoints)
        self.assertEqual(result["source_coordinate_space"], "original_image_px")

    def test_transform_labels_transforms_ball_center_and_marks_coordinate_spaces(self):
        labels = {
            "skel": {
                "right_elbow": np.array([[0.0, 0.0], [0.0, 0.0]]),
                "left_elbow": np.array([[10.0, 20.0]]),
            },
            "skel_status": {
                "right_elbow": np.array(["visible", "not_annotated"], dtype=object),
                "left_elbow": np.array(["occluded"], dtype=object),
            },
            "rack": {}, "rack_status": {}, "court": {}, "ball": {}, "face": {},
            "contacts": [], "ballc": {0: [10.0, 20.0]},
            "player_tracks": {"10": {"keypoints": {"right_elbow": np.array([[10.0, 20.0]])}}},
        }
        transformed = transform_labels(labels, W=100, k=2.0, mirror=True)
        self.assertEqual(transformed["ballc"][0].tolist(), [180.0, 40.0])
        self.assertEqual(transformed["skel"]["left_elbow"][0].tolist(), [200.0, 0.0])
        self.assertEqual(transformed["skel"]["left_elbow"][1].tolist(), [0.0, 0.0])
        self.assertEqual(transformed["skel"]["right_elbow"][0].tolist(), [180.0, 40.0])
        self.assertEqual(transformed["skel_status"]["left_elbow"][0], "visible")
        self.assertEqual(transformed["skel_status"]["right_elbow"][0], "occluded")
        self.assertEqual(transformed["source_coordinate_space"], "original_image_px")
        self.assertEqual(transformed["legacy_coordinate_space"], "working_image_px")
        # Raw per-track coordinates are retained for provenance.
        self.assertEqual(
            transformed["player_tracks"]["10"]["keypoints"]["right_elbow"][0].tolist(),
            [10.0, 20.0],
        )

    def test_rejects_out_of_range_frame(self):
        xml = FIXTURE.replace('<skeleton frame="1">', '<skeleton frame="3">', 1)
        with self.assertRaisesRegex(ValueError, "outside"):
            self.parse_fixture(xml, total_frames=3)


if __name__ == "__main__":
    unittest.main()
