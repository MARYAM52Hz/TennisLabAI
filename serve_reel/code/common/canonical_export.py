"""Build a Canonical Research Record from loss-aware CVAT parser output.

This adapter is separate from the legacy labels.pkl analysis path. Callers must
supply record/session/video metadata and presentation timestamps; the adapter
never guesses acquisition provenance, frame timing, participant identity, serve
windows, or review approval.
"""
from copy import deepcopy
import math
from urllib.parse import quote


def _stable_id(*parts):
    return ":".join(quote(str(part), safe="-_.") for part in parts)


def _track_attributes(track):
    return {str(k): str(v) for k, v in (track.get("attributes") or {}).items()}


def _source_metadata(source_format, label, shape_type, track_attrs, shape_attrs,
                     annotation_profile_id=None):
    metadata = {
        "format": source_format,
        "label": label,
        "shape_type": shape_type,
        "track_attributes": {str(k): str(v) for k, v in (track_attrs or {}).items()},
        "shape_attributes": {str(k): str(v) for k, v in (shape_attrs or {}).items()},
    }
    if annotation_profile_id is not None:
        metadata["annotation_profile_id"] = annotation_profile_id
    return metadata


def _source():
    # CVAT XML alone does not establish who created or interpolated a shape.
    return {
        "kind": "imported", "tool": "CVAT", "model_id": None,
        "annotator_id": None, "created_at": None, "confidence": None,
        "confidence_semantics": None,
    }

def _event_source():
    # Event sources use the Protocol shared $defs/source contract.
    return {
        "kind": "imported", "tool": "CVAT", "model_id": None,
        "annotator_id": None,
    }


def _map_contact_serve_context(record, parsed):
    """Map only explicitly defined CVAT contact attributes into serve_context."""
    contact_tracks = [
        item for item in parsed.get("contact_tracks", [])
        if item.get("label") == "B_contact_racket"
        and item.get("visibility") == "visible"
    ]
    if not contact_tracks:
        return

    mappings = {
        "stroke_type": ("serve_type", {
            "serve_flat": "flat",
            "serve_kick": "kick",
            "serve_slice": "slice",
            "unknown": "unknown",
        }),
        "spin": ("spin", {
            "topspin": "topspin",
            "backspin": "backspin",
            "flat": "flat",
            "unknown": "unknown",
        }),
    }
    context = record.get("serve_context")
    if context is None:
        context = {}
    elif not isinstance(context, dict):
        raise ValueError("record_context.serve_context must be an object")

    mapped_any = False
    for source_name, (target_name, value_map) in mappings.items():
        raw_values = [
            str(item.get("track_attributes", {}).get(source_name, "")).strip()
            for item in contact_tracks
        ]
        # CVAT XML does not distinguish an untouched default from an explicit
        # selection. Treat the neutral "unknown" default as absent metadata.
        raw_values = [value for value in raw_values if value and value != "unknown"]
        if not raw_values:
            continue
        canonical_values = {value_map.get(value, "unknown") for value in raw_values}
        if len(canonical_values) > 1:
            raise ValueError(
                "Conflicting CVAT B_contact_racket values for %s: %s"
                % (source_name, ", ".join(sorted(raw_values)))
            )
        mapped_value = next(iter(canonical_values))
        if target_name in context and context[target_name] != mapped_value:
            raise ValueError(
                "record_context.serve_context.%s conflicts with CVAT %s"
                % (target_name, source_name)
            )
        context.setdefault(target_name, mapped_value)
        mapped_any = True

    if mapped_any:
        context.setdefault("source", _event_source())
        record["serve_context"] = context


def _resolve_contact_participant(contact, parsed, participants):
    """Resolve a known contact player selector through an explicit player track map.

    CVAT's local player_id is only a selector. An untouched 'unknown' default
    remains unassigned; a known selector must resolve unambiguously.
    """
    attrs = contact.get("track_attributes") or {}
    local_player_id = str(attrs.get("player_id", "unknown")).strip() or "unknown"
    if local_player_id == "unknown":
        return None

    matches = [
        str(track_id)
        for track_id, track in parsed.get("player_tracks", {}).items()
        if str((track.get("attributes") or {}).get("player_id", "unknown")).strip()
        == local_player_id
    ]
    if not matches:
        raise ValueError(
            "Contact player_id=%s does not match a P_player_skeleton track"
            % local_player_id
        )

    mapped = set()
    for track_id in matches:
        participant_id = participants.get(track_id)
        if not isinstance(participant_id, str) or not participant_id.strip():
            raise ValueError(
                "No explicit participant_id_by_track mapping for contact player track %s"
                % track_id
            )
        mapped.add(participant_id)
    if len(mapped) != 1:
        raise ValueError(
            "Contact player_id=%s resolves to conflicting canonical participants: %s"
            % (local_player_id, ", ".join(sorted(mapped)))
        )
    return next(iter(mapped))


def _map_frame_tags_to_phases(record, parsed, stream_id, timestamps, timestamp, participants):
    """Convert explicit CVAT phase-boundary tag pairs into canonical intervals."""
    tags = parsed.get("frame_tags") or []
    if not tags:
        return

    start_label = "E_serve_phase_start"
    end_label = "E_serve_phase_end"
    allowed_labels = {start_label, end_label}
    legacy = sorted({
        str(tag.get("label", "")) for tag in tags
        if tag.get("label") == "E_serve_stage"
    })
    if legacy:
        raise ValueError(
            "Legacy E_serve_stage frame tags do not define interval boundaries; "
            "use paired E_serve_phase_start and E_serve_phase_end tags"
        )

    unsupported = sorted({
        str(tag.get("label", "")) for tag in tags
        if tag.get("label") not in allowed_labels
    })
    if unsupported:
        raise ValueError("Unsupported CVAT frame tag labels: " + ", ".join(unsupported))

    phase_order = {
        name: index for index, name in enumerate(
            ("start", "release", "loading", "cocking",
             "acceleration", "deceleration", "finish")
        )
    }
    boundaries = {}
    for tag in tags:
        label = tag.get("label")
        try:
            frame = int(tag["frame"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("CVAT phase boundary tag has an invalid frame index")
        if frame < 0 or frame >= len(timestamps):
            raise ValueError("CVAT phase boundary frame %d has no supplied timestamp" % frame)

        attrs = tag.get("attributes") or {}
        phase_type = str(attrs.get("phase_type", "")).strip()
        player_id = str(attrs.get("player_id", "unknown")).strip() or "unknown"
        if phase_type not in phase_order:
            raise ValueError(
                "CVAT phase boundary at frame %d requires a supported phase_type; got %r"
                % (frame, phase_type)
            )
        key = (player_id, phase_type)
        side = "start" if label == start_label else "end"
        pair = boundaries.setdefault(key, {})
        if side in pair:
            raise ValueError(
                "Duplicate %s boundary for player_id=%s phase_type=%s"
                % (side, player_id, phase_type)
            )
        pair[side] = (frame, timestamp(frame))

    intervals_by_player = {}
    new_phases = []
    windows = [
        item for item in record.get("serve_windows", [])
        if item.get("stream_id") == stream_id
    ]
    for (player_id, phase_type), pair in boundaries.items():
        if "start" not in pair or "end" not in pair:
            missing = "start" if "start" not in pair else "end"
            raise ValueError(
                "Unmatched phase boundary: missing %s for player_id=%s phase_type=%s"
                % (missing, player_id, phase_type)
            )
        start_frame, start_time = pair["start"]
        end_frame, end_time = pair["end"]
        if end_time <= start_time:
            raise ValueError(
                "Phase interval must have positive duration: player_id=%s phase_type=%s"
                % (player_id, phase_type)
            )
        if not windows:
            raise ValueError("No serve_window exists for stream_id=%s" % stream_id)
        if not any(
            float(window["start_timestamp_s"]) <= start_time
            and end_time <= float(window["end_timestamp_s"])
            for window in windows
        ):
            raise ValueError(
                "Phase interval falls outside the declared serve_window: "
                "player_id=%s phase_type=%s" % (player_id, phase_type)
            )
        phase_id = _stable_id("phase", stream_id, player_id, phase_type)
        new_phases.append({
            "_cvat_player_id": player_id,
            "phase_id": phase_id,
            "phase_type": phase_type,
            "stream_id": stream_id,
            "start_timestamp_s": start_time,
            "end_timestamp_s": end_time,
            "source": _event_source(),
        })
        intervals_by_player.setdefault(player_id, []).append(
            (phase_order[phase_type], start_time, end_time, phase_type)
        )

    for player_id, intervals in intervals_by_player.items():
        intervals.sort(key=lambda item: (item[1], item[0]))
        previous_order = -1
        previous_end = None
        for order, start_time, end_time, phase_type in intervals:
            if order <= previous_order:
                raise ValueError(
                    "Serve phases are out of the declared phase order for player_id=%s at %s"
                    % (player_id, phase_type)
                )
            if previous_end is not None and start_time < previous_end:
                raise ValueError(
                    "Serve phase intervals overlap for player_id=%s at %s"
                    % (player_id, phase_type)
                )
            previous_order = order
            previous_end = end_time

    # Resolve CVAT's local player selector through an explicit track-to-participant
    # mapping supplied by the caller. Never treat CVAT player_id as canonical identity.
    player_tracks = parsed.get("player_tracks", {})
    for phase in new_phases:
        local_player_id = phase.pop("_cvat_player_id")
        if local_player_id == "unknown":
            raise ValueError(
                "CVAT phase boundary requires a known player_id; 'unknown' cannot "
                "be assigned to a canonical participant"
            )
        matching_tracks = [
            (str(track_id), track)
            for track_id, track in player_tracks.items()
            if str((track.get("attributes") or {}).get("player_id", "unknown")).strip()
            == local_player_id
        ]
        if not matching_tracks:
            raise ValueError(
                "No P_player_skeleton track matches CVAT phase player_id=%s"
                % local_player_id
            )
        mapped_ids = set()
        for track_id, _track in matching_tracks:
            participant_id = participants.get(track_id)
            if not isinstance(participant_id, str) or not participant_id.strip():
                raise ValueError(
                    "No explicit participant_id_by_track mapping for player track %s "
                    "(CVAT player_id=%s)" % (track_id, local_player_id)
                )
            mapped_ids.add(participant_id)
        if len(mapped_ids) != 1:
            raise ValueError(
                "CVAT player_id=%s resolves to conflicting canonical participants: %s"
                % (local_player_id, ", ".join(sorted(mapped_ids)))
            )
        phase["participant_id"] = next(iter(mapped_ids))
        phase["phase_id"] = _stable_id(
            "phase", stream_id, phase["participant_id"], phase["phase_type"]
        )

    existing_ids = {item.get("phase_id") for item in record.get("phases", [])}
    for phase in new_phases:
        if phase["phase_id"] in existing_ids:
            raise ValueError(
                "Phase ID already exists in record_context.phases: " + phase["phase_id"]
            )

    record["phases"].extend(new_phases)


def _observation(*, observation_id, stream_id, frame, timestamp_s, object_id,
                 category, track_id, participant_id, keypoint_name, geometry,
                 visibility, source_metadata):
    return {
        "observation_id": observation_id,
        "stream_id": stream_id,
        "frame_index": int(frame),
        "timestamp_s": float(timestamp_s),
        "object": {
            "object_id": object_id, "category": category,
            "track_id": str(track_id) if track_id is not None else None,
            "participant_id": participant_id, "keypoint_name": keypoint_name,
        },
        "geometry": geometry,
        "visibility": visibility,
        "source": _source(),
        "review_status": "unreviewed",
        "supersedes_observation_id": None,
        "uncertainty": None,
        "source_metadata": source_metadata,
    }


def _point_geometry(xy, width, height):
    if len(xy) < 2 or not all(math.isfinite(float(value)) for value in xy[:2]):
        raise ValueError("point coordinates must be finite numeric values")
    return {
        "type": "point", "coordinate_space": "original_image_px",
        "image_width_px": int(width), "image_height_px": int(height),
        "data": {"x": float(xy[0]), "y": float(xy[1])},
    }


def _ellipse_geometry(values, width, height, shape_attrs):
    cx, cy, rx, ry = [float(v) for v in values[:4]]
    if not all(math.isfinite(value) for value in (cx, cy, rx, ry)):
        raise ValueError("ellipse geometry must contain finite numeric values")
    if rx < 0 or ry < 0:
        raise ValueError("ellipse radii must be non-negative")
    data = {"cx": cx, "cy": cy, "rx": rx, "ry": ry}
    if "rotation" in shape_attrs:
        try:
            data["rotation"] = float(shape_attrs["rotation"])
        except (TypeError, ValueError):
            pass
    return {
        "type": "ellipse", "coordinate_space": "original_image_px",
        "image_width_px": int(width), "image_height_px": int(height),
        "data": data,
    }


def _infer_parser_frame_count(parsed):
    lengths = []
    for group_name in ("player_tracks", "racket_tracks", "court_tracks"):
        for track in parsed.get(group_name, {}).values():
            for series in track.get("keypoints", {}).values():
                lengths.append(len(series))
    for group_name in ("ball_tracks",):
        for track in parsed.get(group_name, {}).values():
            frames = list(track.get("ellipses", {}).keys())
            if frames:
                lengths.append(max(int(frame) for frame in frames) + 1)
    for track in parsed.get("ball_center_tracks", {}).values():
        frames = list(track.get("points", {}).keys())
        if frames:
            lengths.append(max(int(frame) for frame in frames) + 1)
    for track in parsed.get("face_tracks", {}).values():
        frames = list(track.get("ellipses", {}).keys())
        if frames:
            lengths.append(max(int(frame) for frame in frames) + 1)
    for contact in parsed.get("contact_tracks", []):
        lengths.append(int(contact["frame"]) + 1)
    for tag in parsed.get("frame_tags", []):
        lengths.append(int(tag["frame"]) + 1)

    inferred = max(lengths) if lengths else None
    declared = parsed.get("total_frames")
    if declared is None:
        return inferred
    if isinstance(declared, bool) or not isinstance(declared, int) or declared <= 0:
        raise ValueError("parsed.total_frames must be a positive integer")
    if inferred is not None and inferred > declared:
        raise ValueError(
            "Parser annotations reference frame %d beyond declared total_frames=%d"
            % (inferred - 1, declared)
        )
    return declared


def _validate_context(record, stream_id, timestamps, width, height):
    required = ("schema_version", "record_id", "dataset", "acquisition_session",
                "video_streams", "provenance", "serve_windows")
    missing = [key for key in required if key not in record]
    if missing:
        raise ValueError("record_context missing required fields: " + ", ".join(missing))
    if not any(item.get("stream_id") == stream_id for item in record["video_streams"]):
        raise ValueError("stream_id is not present in record_context.video_streams")
    if not isinstance(width, int) or width <= 0 or not isinstance(height, int) or height <= 0:
        raise ValueError("image_width_px and image_height_px must be positive integers")
    if not timestamps:
        raise ValueError("frame_timestamps_s must contain one timestamp per decoded frame")
    previous = None
    for index, value in enumerate(timestamps):
        value = float(value)
        if not math.isfinite(value) or value < 0:
            raise ValueError("frame timestamp %d must be finite and non-negative" % index)
        if previous is not None and value < previous:
            raise ValueError("frame_timestamps_s must be monotonically non-decreasing")
        previous = value



def _validate_cvat_import_manifest(manifest, profile):
    """Require a traceable, profile-matched CVAT import manifest.

    This validates manifest structure and internal linkage only. The importer
    remains responsible for retrieving the real CVAT task configuration and
    verifying its normalized equivalence before declaring that match.
    """
    if not isinstance(manifest, dict):
        raise ValueError("cvat_import_manifest is required for player skeleton export")
    required = (
        "manifest_schema_version", "manifest_id", "source_system",
        "cvat_instance_ref", "project_id", "task_id", "annotation_export",
        "task_configuration", "annotation_profile", "importer",
    )
    missing = [key for key in required if key not in manifest]
    if missing:
        raise ValueError("CVAT import manifest is missing required fields: " + ", ".join(missing))
    if manifest["manifest_schema_version"] != "1.0.0" or manifest["source_system"] != "CVAT":
        raise ValueError("Unsupported CVAT import manifest version or source system")
    for key in ("project_id", "task_id"):
        value = manifest[key]
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError("CVAT import manifest %s must be a positive integer" % key)
    if not isinstance(manifest["cvat_instance_ref"], str) or not manifest["cvat_instance_ref"].strip():
        raise ValueError("CVAT import manifest requires a non-empty cvat_instance_ref")

    export = manifest["annotation_export"]
    config = manifest["task_configuration"]
    binding = manifest["annotation_profile"]
    importer = manifest["importer"]
    for section, field in ((export, "sha256"), (config, "sha256")):
        digest = section.get(field) if isinstance(section, dict) else None
        if not isinstance(digest, str) or len(digest) != 64 or any(
            char not in "0123456789abcdefABCDEF" for char in digest
        ):
            raise ValueError("CVAT import manifest requires valid SHA-256 checksums")
    if export.get("format") != "CVAT for video 1.1":
        raise ValueError("Unsupported CVAT annotation export format")
    if binding.get("profile_id") != profile.get("profile_id"):
        raise ValueError("CVAT import manifest annotation profile ID does not match the record profile")
    if binding.get("version") != profile.get("version"):
        raise ValueError("CVAT import manifest annotation profile version does not match the record profile")
    if binding.get("registered_config_blob_sha1") != profile.get("source_config_blob_sha1"):
        raise ValueError("CVAT import manifest registered config fingerprint does not match the record profile")
    if binding.get("task_config_match") not in ("exact_content", "normalized_equivalent"):
        raise ValueError("CVAT task configuration has not been verified against the registered profile")
    if not isinstance(importer.get("name"), str) or not importer["name"].strip():
        raise ValueError("CVAT import manifest requires importer identity")
    commit = importer.get("source_commit")
    if not isinstance(commit, str) or len(commit) != 40 or any(
        char not in "0123456789abcdefABCDEF" for char in commit
    ):
        raise ValueError("CVAT import manifest requires a valid importer source commit")


def build_canonical_record(parsed, *, record_context, stream_id,
                           frame_timestamps_s, image_width_px, image_height_px,
                           participant_id_by_track=None, annotation_profile_id=None,
                           cvat_import_manifest=None):
    """Convert parser output into canonical observations and events for one stream.

    record_context supplies dataset, acquisition session, video stream, serve
    window(s), provenance and any already-reviewed phases/events. The timestamp
    sequence must align with CVAT frame indices and come from presentation
    timestamps or an explicitly declared timing derivation.
    """
    record = deepcopy(record_context)
    player_tracks = parsed.get("player_tracks", {})
    if player_tracks:
        if not annotation_profile_id:
            raise ValueError(
                "annotation_profile_id is required when exporting player skeleton tracks"
            )
        profiles = record.get("annotation_profiles", [])
        matches = [
            profile for profile in profiles
            if profile.get("profile_id") == annotation_profile_id
        ]
        if len(matches) != 1:
            raise ValueError(
                "annotation_profile_id must resolve to exactly one record_context.annotation_profiles entry"
            )
        profile = matches[0]
        registered_blob = profile.get("source_config_blob_sha1")
        _validate_cvat_import_manifest(cvat_import_manifest, profile)
        profile_names = profile.get("keypoint_names")
        profile_count = profile.get("point_count")
        if (not isinstance(profile_names, list) or not profile_names
                or any(not isinstance(name, str) or not name for name in profile_names)
                or len(profile_names) != len(set(profile_names))
                or profile_count != len(profile_names)):
            raise ValueError(
                "Registered annotation profile must declare a unique ordered keypoint_names list "
                "whose length matches point_count"
            )
        profile_index = {name: index for index, name in enumerate(profile_names)}
        for track_id, track in player_tracks.items():
            keypoints = track.get("keypoints", {})
            unknown = sorted(set(keypoints) - set(profile_index))
            if unknown:
                raise ValueError(
                    "Player track %s contains keypoints outside annotation profile: %s"
                    % (track_id, ", ".join(unknown))
                )
            for frame, ordered_names in track.get("keypoint_order_by_frame", {}).items():
                if len(ordered_names) != len(set(ordered_names)):
                    raise ValueError(
                        "Duplicate player keypoint names in track %s frame %s" % (track_id, frame)
                    )
                unknown_ordered = [name for name in ordered_names if name not in profile_index]
                if unknown_ordered:
                    raise ValueError(
                        "Unknown player keypoints in track %s frame %s: %s"
                        % (track_id, frame, ", ".join(unknown_ordered))
                    )
                indices = [profile_index[name] for name in ordered_names]
                if indices != sorted(indices):
                    raise ValueError(
                        "Player keypoint order conflicts with registered profile in track %s frame %s"
                        % (track_id, frame)
                    )
    _map_contact_serve_context(record, parsed)
    timestamps = [float(value) for value in frame_timestamps_s]
    width, height = image_width_px, image_height_px
    _validate_context(record, stream_id, timestamps, width, height)
    expected_frames = _infer_parser_frame_count(parsed)
    if expected_frames is not None and len(timestamps) != expected_frames:
        raise ValueError(
            "frame_timestamps_s must contain one timestamp per parser frame "
            "(expected %d, got %d)" % (expected_frames, len(timestamps))
        )
    record.setdefault("annotations", [])
    record.setdefault("events", [])
    record.setdefault("phases", [])
    participants = participant_id_by_track or {}
    source_format = parsed.get("source_format", "CVAT for video 1.1")
    if source_format != "CVAT for video 1.1":
        raise ValueError("Unsupported source format: %s" % source_format)

    def timestamp(frame):
        if frame < 0 or frame >= len(timestamps):
            raise ValueError("CVAT frame %d has no supplied timestamp" % frame)
        return timestamps[frame]

    _map_frame_tags_to_phases(record, parsed, stream_id, timestamps, timestamp, participants)

    def append_point_track(track, category, label, profile_id=None):
        track_id = str(track["track_id"])
        attrs = _track_attributes(track)
        for name, coordinates in track.get("keypoints", {}).items():
            statuses = track.get("visibility", {}).get(name, [])
            shapes = track.get("shape_attributes", {}).get(name, {})
            for frame, xy in enumerate(coordinates):
                visibility = str(statuses[frame]) if frame < len(statuses) else "not_annotated"
                if visibility == "not_annotated":
                    continue
                if visibility not in ("visible", "occluded", "outside", "uncertain"):
                    visibility = "uncertain"
                shape_attrs = shapes.get(frame, {}) if isinstance(shapes, dict) else {}
                object_id = _stable_id(category, track_id, name)
                record["annotations"].append(_observation(
                    observation_id=_stable_id("obs", stream_id, category, track_id, name, frame),
                    stream_id=stream_id, frame=frame, timestamp_s=timestamp(frame),
                    object_id=object_id, category=category, track_id=track_id,
                    participant_id=participants.get(track_id), keypoint_name=name,
                    geometry=_point_geometry(xy, width, height), visibility=visibility,
                    source_metadata=_source_metadata(
                        source_format, label, "skeleton", attrs, shape_attrs,
                        annotation_profile_id=profile_id,
                    ),
                ))

    for track in parsed.get("player_tracks", {}).values():
        for name in track.get("keypoints", {}):
            category = "hand_keypoint" if name.endswith(("_index", "_thumb")) else "body_keypoint"
            append_point_track(
                track, category, track.get("label", "P_player_skeleton"),
                profile_id=annotation_profile_id,
            )

    for track in parsed.get("racket_tracks", {}).values():
        append_point_track(track, "racket_part", track.get("label", "R_racket_skeleton"))

    for track in parsed.get("court_tracks", {}).values():
        append_point_track(track, "court", track.get("label", "C_structured_court"))

    for track_id, track in parsed.get("ball_tracks", {}).items():
        attrs = _track_attributes(track)
        for frame, ellipse in track.get("ellipses", {}).items():
            frame = int(frame)
            visibility = track.get("visibility", {}).get(frame, "uncertain")
            if visibility not in ("visible", "occluded", "outside", "uncertain"):
                visibility = "uncertain"
            shape_attrs = {str(k): str(v) for k, v in track.get("shape_attributes", {}).get(frame, {}).items()}
            record["annotations"].append(_observation(
                observation_id=_stable_id("obs", stream_id, "ball", track_id, frame),
                stream_id=stream_id, frame=frame, timestamp_s=timestamp(frame),
                object_id=_stable_id("ball", track_id), category="ball", track_id=track_id,
                participant_id=None, keypoint_name=None,
                geometry=_ellipse_geometry(ellipse, width, height, shape_attrs),
                visibility=visibility,
                source_metadata=_source_metadata(source_format, track.get("label", "B_ball"),
                                                 "ellipse", attrs, shape_attrs),
            ))

    for track_id, track in parsed.get("face_tracks", {}).items():
        attrs = _track_attributes(track)
        for frame, ellipse in track.get("ellipses", {}).items():
            frame = int(frame)
            visibility = track.get("visibility", {}).get(frame, "uncertain")
            shape_attrs = {str(k): str(v) for k, v in track.get("shape_attributes", {}).get(frame, {}).items()}
            record["annotations"].append(_observation(
                observation_id=_stable_id("obs", stream_id, "racket_face", track_id, frame),
                stream_id=stream_id, frame=frame, timestamp_s=timestamp(frame),
                object_id=_stable_id("racket_face", track_id), category="racket_part",
                track_id=track_id, participant_id=None, keypoint_name=None,
                geometry=_ellipse_geometry(ellipse, width, height, shape_attrs),
                visibility=visibility if visibility in ("visible", "occluded", "outside", "uncertain") else "uncertain",
                source_metadata=_source_metadata(source_format, track.get("label", "R_racket_face"),
                                                 "ellipse", attrs, shape_attrs),
            ))

    for track_id, track in parsed.get("ball_center_tracks", {}).items():
        attrs = _track_attributes(track)
        for frame, xy in track.get("points", {}).items():
            frame = int(frame)
            visibility = track.get("visibility", {}).get(frame, "uncertain")
            shape_attrs = {str(k): str(v) for k, v in track.get("shape_attributes", {}).get(frame, {}).items()}
            record["annotations"].append(_observation(
                observation_id=_stable_id("obs", stream_id, "ball_center", track_id, frame),
                stream_id=stream_id, frame=frame, timestamp_s=timestamp(frame),
                object_id=_stable_id("ball_center", track_id), category="ball",
                track_id=track_id, participant_id=None, keypoint_name="center",
                geometry=_point_geometry(xy, width, height),
                visibility=visibility if visibility in ("visible", "occluded", "outside", "uncertain") else "uncertain",
                source_metadata=_source_metadata(source_format, track.get("label", "B_ball_center"),
                                                 "points", attrs, shape_attrs),
            ))

    for contact in parsed.get("contact_tracks", []):
        frame = int(contact["frame"])
        track_id = str(contact["track_id"])
        label = contact["label"]
        shape_attrs = {str(k): str(v) for k, v in contact.get("shape_attributes", {}).items()}
        obs_id = _stable_id("obs", stream_id, "contact", track_id, frame)
        record["annotations"].append(_observation(
            observation_id=obs_id, stream_id=stream_id, frame=frame,
            timestamp_s=timestamp(frame), object_id=_stable_id("contact", track_id),
            category="other", track_id=track_id, participant_id=None,
            keypoint_name=None, geometry=_point_geometry(contact["point"], width, height),
            visibility=contact["visibility"],
            source_metadata=_source_metadata(source_format, label, "points",
                                             contact.get("track_attributes", {}), shape_attrs),
        ))
        event_type = {
            "B_contact_racket": "racket_ball_contact",
            "B_contact_ground": "ball_ground_contact",
        }.get(label)
        if event_type and contact["visibility"] == "visible":
            event_participant_id = (
                _resolve_contact_participant(contact, parsed, participants)
                if event_type == "racket_ball_contact" else None
            )
            record["events"].append({
                "event_id": _stable_id("event", stream_id, event_type, track_id, frame),
                "event_type": event_type, "stream_id": stream_id,
                "timestamp_s": timestamp(frame),
                "participant_id": event_participant_id,
                "evidence_observation_ids": [obs_id],
                "source": _event_source(),
            })

    return record
