"""Builders for auditable dataset-quality, validation and research-report artifacts.

This module deliberately does not infer scientific approval from model confidence
or produce a composite dataset score. It validates explicit assessments and
derives task eligibility only from declared dimension requirements.
"""
from copy import deepcopy
import math


SCHEMA_VERSION = "1.0.0"
DIMENSION_STATUSES = {
    "passed", "passed_with_limitations", "pending", "failed",
    "not_assessed", "not_applicable",
}
ELIGIBILITY_STATUSES = {
    "eligible", "eligible_with_limitations", "ineligible",
    "not_assessed", "not_applicable",
}
VALIDATION_STATUSES = {
    "passed", "passed_with_limitations", "failed", "pending", "not_assessed",
}
REFERENCE_KINDS = {
    "human_adjudication", "motion_capture", "high_speed_video",
    "calibrated_sensor", "instrumented_measurement", "other", "none",
}


def _nonempty(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("%s must be a non-empty string" % field)
    return value


def _validate_target(target):
    if not isinstance(target, dict):
        raise ValueError("target must be an object")
    if target.get("target_type") not in {
        "asset", "stream", "record", "participant", "session",
        "dataset", "analysis", "metric",
    }:
        raise ValueError("unsupported target.target_type")
    _nonempty(target.get("target_id"), "target.target_id")


def _validate_refs(refs, field):
    if not isinstance(refs, list):
        raise ValueError("%s must be a list" % field)
    for index, ref in enumerate(refs):
        if not isinstance(ref, dict):
            raise ValueError("%s[%d] must be an object" % (field, index))
        _nonempty(ref.get("artifact_id"), "%s[%d].artifact_id" % (field, index))
        _nonempty(ref.get("artifact_type"), "%s[%d].artifact_type" % (field, index))
        digest = ref.get("sha256")
        if digest is not None and (
            not isinstance(digest, str) or len(digest) != 64
            or any(ch not in "0123456789abcdefABCDEF" for ch in digest)
        ):
            raise ValueError("%s[%d].sha256 must be a 64-character hex digest" % (field, index))


def evaluate_task_eligibility(required_dimensions, dimension_statuses):
    """Derive eligibility from explicit dimension states, never from a global score.

    required_dimensions maps analysis names to dimension names. The caller must
    provide assessed statuses; absent dimensions are treated as not assessed.
    """
    if not isinstance(required_dimensions, dict) or not isinstance(dimension_statuses, dict):
        raise ValueError("requirements and dimension_statuses must be objects")
    results = []
    for analysis_type, required in required_dimensions.items():
        _nonempty(analysis_type, "analysis_type")
        if not isinstance(required, (list, tuple)) or not required:
            raise ValueError("each analysis type requires at least one dimension")
        states = []
        for dimension in required:
            _nonempty(dimension, "required dimension")
            state = dimension_statuses.get(dimension, "not_assessed")
            if state not in DIMENSION_STATUSES:
                raise ValueError("unsupported status for dimension %s: %r" % (dimension, state))
            states.append((dimension, state))
        failed = [name for name, state in states if state in {"failed", "not_applicable"}]
        pending = [name for name, state in states if state in {"pending", "not_assessed"}]
        limited = [name for name, state in states if state == "passed_with_limitations"]
        if failed:
            status = "ineligible"
            reasons = ["DIMENSION_FAILED:%s" % name for name in failed]
        elif pending:
            status = "not_assessed"
            reasons = ["DIMENSION_NOT_ASSESSED:%s" % name for name in pending]
        elif limited:
            status = "eligible_with_limitations"
            reasons = ["DIMENSION_LIMITED:%s" % name for name in limited]
        else:
            status, reasons = "eligible", []
        results.append({
            "analysis_type": analysis_type,
            "status": status,
            "reason_codes": reasons,
            "evidence_refs": [],
            "limitations": [],
        })
    return results


def build_dataset_quality_report(*, report_id, target, assessed_at, assessor_mode,
                                 dimensions, task_eligibility, input_refs=None,
                                 assessor_id=None, limitations=None):
    _nonempty(report_id, "report_id")
    _validate_target(target)
    _nonempty(assessed_at, "assessed_at")
    if assessor_mode not in {"automated", "human", "mixed"}:
        raise ValueError("assessor_mode must be automated, human or mixed")
    if not isinstance(dimensions, list) or not dimensions:
        raise ValueError("dimensions must be a non-empty list")
    for item in dimensions:
        if item.get("status") not in DIMENSION_STATUSES:
            raise ValueError("invalid quality dimension status")
        if not isinstance(item.get("checks"), list):
            raise ValueError("each dimension requires a checks list")
    if not isinstance(task_eligibility, list):
        raise ValueError("task_eligibility must be a list")
    for item in task_eligibility:
        if item.get("status") not in ELIGIBILITY_STATUSES:
            raise ValueError("invalid task eligibility status")
    refs = input_refs or []
    _validate_refs(refs, "input_refs")
    report = {
        "report_type": "dataset_quality",
        "schema_version": SCHEMA_VERSION,
        "report_id": report_id,
        "target": deepcopy(target),
        "assessed_at": assessed_at,
        "assessor": {"mode": assessor_mode, "assessor_id": assessor_id},
        "input_refs": deepcopy(refs),
        "dimensions": deepcopy(dimensions),
        "task_eligibility": deepcopy(task_eligibility),
        "limitations": list(limitations or []),
    }
    if "overall_score" in report:
        raise ValueError("composite quality scores are not supported")
    return report


def build_scientific_validation_report(*, validation_id, target, validation_scope,
                                        method, reference_standard, sample, metrics,
                                        decision, created_at, input_refs=None,
                                        limitations=None):
    _nonempty(validation_id, "validation_id")
    _validate_target(target)
    _nonempty(validation_scope, "validation_scope")
    if not isinstance(method, dict) or not method.get("method_id") or not method.get("method_version"):
        raise ValueError("method_id and method_version are required")
    if not isinstance(reference_standard, dict):
        raise ValueError("reference_standard must be an object")
    kind = reference_standard.get("kind")
    if kind not in REFERENCE_KINDS:
        raise ValueError("unsupported reference standard kind")
    if not isinstance(reference_standard.get("limitations"), list):
        raise ValueError("reference_standard.limitations must be a list")
    if not isinstance(sample, dict) or isinstance(sample.get("n"), bool) or not isinstance(sample.get("n"), int) or sample["n"] < 0:
        raise ValueError("sample.n must be a non-negative integer")
    if not isinstance(metrics, list):
        raise ValueError("metrics must be a list")
    for metric in metrics:
        value = metric.get("value")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("metric values must be finite numbers")
        if not isinstance(metric.get("unit"), str):
            raise ValueError("each metric requires a unit")
        interval = metric.get("confidence_interval")
        if interval is not None and (
            len(interval) != 2 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in interval)
            or interval[0] > interval[1]
        ):
            raise ValueError("confidence_interval must be an ordered pair of finite numbers")
    if not isinstance(decision, dict) or decision.get("status") not in VALIDATION_STATUSES:
        raise ValueError("invalid validation decision")
    if decision["status"] in {"passed", "passed_with_limitations"} and kind == "none":
        raise ValueError("a passed validation requires a declared reference standard")
    refs = input_refs or []
    _validate_refs(refs, "input_refs")
    _nonempty(created_at, "created_at")
    return {
        "report_type": "scientific_validation",
        "schema_version": SCHEMA_VERSION,
        "validation_id": validation_id,
        "target": deepcopy(target),
        "validation_scope": validation_scope,
        "method": deepcopy(method),
        "reference_standard": deepcopy(reference_standard),
        "sample": deepcopy(sample),
        "metrics": deepcopy(metrics),
        "decision": deepcopy(decision),
        "input_refs": deepcopy(refs),
        "limitations": list(limitations or []),
        "created_at": created_at,
    }


def build_research_report_manifest(*, report_id, study_id, created_at,
                                   research_question, dataset_refs, software,
                                   analysis_refs=None, model_run_refs=None,
                                   preprocessing_refs=None, calibration_refs=None,
                                   quality_report_refs=None, validation_report_refs=None,
                                   inclusion=None, exclusion=None,
                                   participant_split_policy=None, limitations=None,
                                   release_status="internal_draft",
                                   privacy_review_ref=None):
    for value, field in ((report_id, "report_id"), (study_id, "study_id"),
                         (created_at, "created_at"), (research_question, "research_question")):
        _nonempty(value, field)
    if not isinstance(software, dict):
        raise ValueError("software must be an object")
    _nonempty(software.get("repository"), "software.repository")
    _nonempty(software.get("commit"), "software.commit")
    if release_status not in {
        "internal_draft", "internal_review", "validated_subset",
        "research_release", "restricted", "withdrawn",
    }:
        raise ValueError("unsupported release_status")
    refs_by_field = {
        "dataset_refs": dataset_refs,
        "analysis_refs": analysis_refs or [],
        "model_run_refs": model_run_refs or [],
        "preprocessing_refs": preprocessing_refs or [],
        "calibration_refs": calibration_refs or [],
        "quality_report_refs": quality_report_refs or [],
        "validation_report_refs": validation_report_refs or [],
    }
    for field, refs in refs_by_field.items():
        _validate_refs(refs, field)
    if privacy_review_ref is not None:
        _validate_refs([privacy_review_ref], "privacy_review_ref")
    return {
        "report_type": "research_report_manifest",
        "schema_version": SCHEMA_VERSION,
        "report_id": report_id,
        "study_id": study_id,
        "created_at": created_at,
        "research_question": research_question,
        **{key: deepcopy(value) for key, value in refs_by_field.items()},
        "software": deepcopy(software),
        "inclusion": list(inclusion or []),
        "exclusion": list(exclusion or []),
        "participant_split_policy": participant_split_policy,
        "limitations": list(limitations or []),
        "release_status": release_status,
        **({"privacy_review_ref": deepcopy(privacy_review_ref)} if privacy_review_ref is not None else {}),
    }
