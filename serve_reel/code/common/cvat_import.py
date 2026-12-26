"""Deterministic CVAT import-manifest builder.

This module deliberately does not authenticate to CVAT. A transport adapter must
retrieve the actual task/export payloads and pass their bytes plus the verified
resource identity into this boundary.
"""
from __future__ import annotations

import hashlib
import json
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import PurePath, PureWindowsPath


MANIFEST_SCHEMA_VERSION = "1.0.0"
SUPPORTED_EXPORT_FORMAT = "CVAT for video 1.1"



def git_blob_sha1(payload: bytes) -> str:
    """Return Git's SHA-1 object ID for an exact blob byte sequence."""
    if not isinstance(payload, bytes):
        raise TypeError("payload must be bytes")
    header = ("blob %d\0" % len(payload)).encode("ascii")
    return hashlib.sha1(header + payload).hexdigest()


def sha256_bytes(payload: bytes) -> str:
    if not isinstance(payload, bytes):
        raise TypeError("payload must be bytes")
    return hashlib.sha256(payload).hexdigest()


def _utc_iso(value):
    if value is None:
        value = datetime.now(timezone.utc)
    if value.tzinfo is None:
        raise ValueError("timestamps must be timezone-aware")
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _json_object(payload: bytes, field_name: str):
    try:
        value = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("%s must be valid UTF-8 JSON bytes" % field_name) from exc
    if not isinstance(value, (dict, list)):
        raise ValueError("%s must decode to a JSON object or array" % field_name)
    return value


def _validate_cvat_xml(xml_bytes: bytes):
    if not isinstance(xml_bytes, bytes) or not xml_bytes:
        raise ValueError("annotation export must be non-empty bytes")
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise ValueError("annotation export is not valid CVAT XML") from exc
    if root.tag != "annotations":
        raise ValueError("annotation export root must be <annotations>")


def _validate_profile(profile):
    if not isinstance(profile, dict):
        raise ValueError("registered_profile must be an object")
    required = ("profile_id", "version", "source_config_blob_sha1", "point_count", "keypoint_names")
    missing = [key for key in required if key not in profile]
    if missing:
        raise ValueError("registered profile missing fields: " + ", ".join(missing))
    for field in ("profile_id", "version"):
        if not isinstance(profile[field], str) or not profile[field].strip():
            raise ValueError("registered profile %s must be non-empty" % field)
    names = profile["keypoint_names"]
    if not isinstance(names, list) or not names or any(
        not isinstance(name, str) or not name.strip() for name in names
    ):
        raise ValueError("registered profile keypoint_names must be non-empty strings")
    point_count = profile["point_count"]
    if (isinstance(point_count, bool) or not isinstance(point_count, int)
            or point_count < 1 or len(names) != len(set(names))
            or point_count != len(names)):
        raise ValueError("registered profile keypoint count/order definition is inconsistent")
    fingerprint = profile["source_config_blob_sha1"]
    if not isinstance(fingerprint, str) or len(fingerprint) != 40 or any(
        char not in "0123456789abcdefABCDEF" for char in fingerprint
    ):
        raise ValueError("registered profile requires a Git blob SHA-1 fingerprint")



def _extract_player_keypoint_names(config, label_name):
    """Read ordered sublabel names from a CVAT skeleton label definition."""
    labels = config.get("labels") if isinstance(config, dict) else config
    if not isinstance(labels, list):
        raise ValueError("CVAT config snapshot must contain a labels array")
    matches = [item for item in labels if isinstance(item, dict) and item.get("name") == label_name]
    if len(matches) != 1:
        raise ValueError("CVAT config must contain exactly one %s label" % label_name)
    label = matches[0]
    if label.get("type") != "skeleton":
        raise ValueError("%s must be a CVAT skeleton label" % label_name)
    sublabels = label.get("sublabels")
    if not isinstance(sublabels, list):
        raise ValueError("%s must define ordered skeleton sublabels" % label_name)
    names = [item.get("name") for item in sublabels if isinstance(item, dict)]
    if len(names) != len(sublabels):
        raise ValueError("CVAT skeleton sublabels must be objects with names")
    return names


def build_cvat_import_manifest(
    *,
    project_id: int,
    task_id: int,
    cvat_instance_ref: str,
    annotation_export_bytes: bytes,
    task_config_snapshot_bytes: bytes,
    task_config_retrieval_method: str,
    registered_config_snapshot_bytes: bytes,
    registered_profile: dict,
    importer_name: str,
    importer_version: str,
    importer_source_commit: str,
    created_at=None,
    retrieved_at=None,
    source_export_id=None,
    export_filename=None,
    job_ids=None,
    source_media_bytes=None,
    environment_ref=None,
    task_config_artifact_ref=None,
    manifest_id=None,
):
    """Build a manifest only when the retrieved task config exactly matches its profile.

    Both configuration byte strings must be canonical UTF-8 JSON snapshots
    produced by the versioned CVAT adapter. Their SHA-256 values are kept
    separately from the registered Git blob SHA-1 fingerprint.
    """
    for name, value in (("project_id", project_id), ("task_id", task_id)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError("%s must be a positive integer" % name)
    if not isinstance(cvat_instance_ref, str) or not cvat_instance_ref.strip():
        raise ValueError("cvat_instance_ref must be non-empty")
    if task_config_retrieval_method not in (
        "cvat_api_task", "cvat_project_backup", "cvat_api_project"
    ):
        raise ValueError("task_config_retrieval_method must identify a supported CVAT retrieval source")
    if task_config_artifact_ref is not None and (
        not isinstance(task_config_artifact_ref, str) or not task_config_artifact_ref.strip()
    ):
        raise ValueError("task_config_artifact_ref must be a non-empty reference or None")
    if not isinstance(importer_name, str) or not importer_name.strip():
        raise ValueError("importer_name must be non-empty")
    if not isinstance(importer_version, str) or not importer_version.strip():
        raise ValueError("importer_version must be non-empty")
    if not isinstance(importer_source_commit, str) or len(importer_source_commit) != 40 or any(
        char not in "0123456789abcdefABCDEF" for char in importer_source_commit
    ):
        raise ValueError("importer_source_commit must be a 40-character Git commit SHA")

    _validate_profile(registered_profile)
    _validate_cvat_xml(annotation_export_bytes)
    actual_config = _json_object(task_config_snapshot_bytes, "task_config_snapshot")
    expected_config = _json_object(registered_config_snapshot_bytes, "registered_config_snapshot")
    registered_blob_sha1 = git_blob_sha1(registered_config_snapshot_bytes)
    if registered_blob_sha1 != registered_profile["source_config_blob_sha1"]:
        raise ValueError(
            "registered configuration bytes do not match the profile's pinned Git blob SHA-1"
        )
    if actual_config != expected_config:
        raise ValueError(
            "retrieved CVAT task configuration does not exactly match the registered profile snapshot"
        )
    expected_keypoints = registered_profile["keypoint_names"]
    actual_keypoints = _extract_player_keypoint_names(
        actual_config, registered_profile.get("cvat_label_name", "P_player_skeleton")
    )
    if actual_keypoints != expected_keypoints:
        raise ValueError(
            "ordered CVAT player keypoints do not exactly match the registered annotation profile"
        )

    if export_filename is not None:
        if (
            not isinstance(export_filename, str)
            or not export_filename.strip()
            or export_filename in (".", "..")
            or "/" in export_filename
            or "\\" in export_filename
            or PurePath(export_filename).name != export_filename
            or PureWindowsPath(export_filename).name != export_filename
        ):
            raise ValueError("export_filename must be a basename, not a local path")

    if job_ids is not None:
        if not isinstance(job_ids, list) or any(
            isinstance(item, bool) or not isinstance(item, int) or item < 1 for item in job_ids
        ) or len(job_ids) != len(set(job_ids)):
            raise ValueError("job_ids must contain unique positive integers")

    if source_media_bytes is not None and not isinstance(source_media_bytes, bytes):
        raise TypeError("source_media_bytes must be bytes or None")

    now = _utc_iso(retrieved_at)
    importer = {
        "name": importer_name,
        "version": importer_version,
        "source_commit": importer_source_commit,
        "environment_ref": environment_ref,
    }
    manifest = {
        "manifest_schema_version": MANIFEST_SCHEMA_VERSION,
        "manifest_id": manifest_id or str(uuid.uuid4()),
        "created_at": _utc_iso(created_at),
        "source_system": "CVAT",
        "cvat_instance_ref": cvat_instance_ref,
        "project_id": project_id,
        "task_id": task_id,
        "annotation_export": {
            "format": SUPPORTED_EXPORT_FORMAT,
            "sha256": sha256_bytes(annotation_export_bytes),
            "retrieved_at": now,
            "source_export_id": source_export_id,
            "filename": export_filename,
        },
        "task_configuration": {
            "retrieval_method": task_config_retrieval_method,
            "sha256": sha256_bytes(task_config_snapshot_bytes),
            "retrieved_at": now,
            "normalization_version": "cvat-task-config-snapshot/1.0.0",
            "artifact_ref": task_config_artifact_ref,
        },
        "annotation_profile": {
            "profile_id": registered_profile["profile_id"],
            "version": registered_profile["version"],
            "registered_config_blob_sha1": registered_profile["source_config_blob_sha1"],
            "task_config_match": "exact_content",
            "match_evidence_ref": None,
        },
        "source_media": {
            "sha256": sha256_bytes(source_media_bytes) if source_media_bytes is not None else None,
            "media_ref": None,
        },
        "importer": importer,
    }
    if job_ids is not None:
        manifest["job_ids"] = sorted(job_ids)
    return manifest
