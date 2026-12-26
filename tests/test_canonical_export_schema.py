"""Validate adapter output against the pinned Protocol JSON Schema."""
import json
import os
import pathlib
import unittest

from jsonschema import Draft202012Validator

from serve_reel.code.common.canonical_export import build_canonical_record as _build_canonical_record
from test_canonical_export import CONTEXT, PARSED, PROFILE_REF


def build_canonical_record(*args, **kwargs):
    kwargs.setdefault("annotation_profile_id", PROFILE_REF["profile_id"])
    kwargs.setdefault(
        "annotation_profile_config_blob_sha1", PROFILE_REF["source_config_blob_sha1"]
    )
    return _build_canonical_record(*args, **kwargs)


class CanonicalExportSchemaIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        schema_path = pathlib.Path(os.environ.get(
            "TENNISLABAI_PROTOCOL_SCHEMA",
            "protocol-schema/schema/canonical_research_record.schema.json",
        ))
        if not schema_path.is_file():
            raise unittest.SkipTest(
                "Protocol schema not checked out; set TENNISLABAI_PROTOCOL_SCHEMA"
            )
        cls.schema = json.loads(schema_path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(cls.schema)
        cls.validator = Draft202012Validator(cls.schema)

    def test_exported_cvat_record_validates_against_protocol_schema(self):
        record = build_canonical_record(
            PARSED,
            record_context=CONTEXT,
            stream_id="video-side-001",
            frame_timestamps_s=[0.0, 0.033, 0.08],
            image_width_px=100,
            image_height_px=80,
            participant_id_by_track={"7": "player-001"},
        )
        errors = sorted(
            self.validator.iter_errors(record),
            key=lambda error: (list(map(str, error.absolute_path)), error.message),
        )
        self.assertEqual(
            errors,
            [],
            "\n".join(
                str(list(error.absolute_path)) + ": " + error.message
                for error in errors
            ),
        )

    def test_mapped_serve_context_validates_against_protocol_schema(self):
        import copy

        parsed = copy.deepcopy(PARSED)
        parsed["contact_tracks"][0]["track_attributes"] = {
            "stroke_type": "serve_kick",
            "spin": "flat",
        }
        record = build_canonical_record(
            parsed,
            record_context=CONTEXT,
            stream_id="video-side-001",
            frame_timestamps_s=[0.0, 0.033, 0.08],
            image_width_px=100,
            image_height_px=80,
        )
        self.assertEqual(record["serve_context"]["serve_type"], "kick")
        self.assertEqual(record["serve_context"]["spin"], "flat")
        self.assertEqual(list(self.validator.iter_errors(record)), [])

    def test_phase_boundary_export_validates_against_protocol_schema(self):
        import copy

        parsed = copy.deepcopy(PARSED)
        parsed["player_tracks"]["7"]["attributes"]["player_id"] = "2"
        parsed["frame_tags"] = [
            {"label": "E_serve_phase_start", "frame": 0,
             "attributes": {"phase_type": "loading", "player_id": "2"}},
            {"label": "E_serve_phase_end", "frame": 2,
             "attributes": {"phase_type": "loading", "player_id": "2"}},
        ]
        record = build_canonical_record(
            parsed,
            record_context=CONTEXT,
            stream_id="video-side-001",
            frame_timestamps_s=[0.0, 0.033, 0.08],
            image_width_px=100,
            image_height_px=80,
            participant_id_by_track={"7": "player-001"},
        )
        self.assertEqual(len(record["phases"]), 1)
        self.assertEqual(record["phases"][0]["participant_id"], "player-001")
        self.assertEqual(list(self.validator.iter_errors(record)), [])

    def test_racket_contact_participant_mapping_validates_against_protocol_schema(self):
        import copy

        parsed = copy.deepcopy(PARSED)
        parsed["player_tracks"]["7"]["attributes"]["player_id"] = "1"
        parsed["contact_tracks"][0]["track_attributes"]["player_id"] = "1"
        record = build_canonical_record(
            parsed,
            record_context=CONTEXT,
            stream_id="video-side-001",
            frame_timestamps_s=[0.0, 0.033, 0.08],
            image_width_px=100,
            image_height_px=80,
            participant_id_by_track={"7": "player-001"},
        )
        event = next(item for item in record["events"]
                     if item["event_type"] == "racket_ball_contact")
        self.assertEqual(event["participant_id"], "player-001")
        self.assertEqual(list(self.validator.iter_errors(record)), [])

    def test_event_source_uses_protocol_shared_source_definition(self):
        record = build_canonical_record(
            PARSED,
            record_context=CONTEXT,
            stream_id="video-side-001",
            frame_timestamps_s=[0.0, 0.033, 0.08],
            image_width_px=100,
            image_height_px=80,
        )
        self.assertEqual(
            set(record["events"][0]["source"]),
            {"kind", "tool", "model_id", "annotator_id"},
        )
        self.assertEqual(list(self.validator.iter_errors(record)), [])


if __name__ == "__main__":
    unittest.main()
