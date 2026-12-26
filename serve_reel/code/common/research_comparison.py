"""Pairing and provenance checks for reproducible research comparisons.

This module prepares identity-matched sample pairs. It deliberately does not
perform statistical inference or silently discard failed predictions.
"""
import json
import math


_VALID_OBSERVATION_STATUSES = {
    "valid", "excluded", "not_evaluated", "inference_failed", "invalid"
}

_STRATIFICATION_FIELDS = {
    "joint": ("joint_id",),
    "view": ("view",),
    "serve_phase": ("serve_phase",),
    "video_quality": ("video_quality_tier", "video_quality"),
    "blur_level": ("blur_level",),
    "occlusion_level": ("occlusion_level",),
    "acquisition_track": ("acquisition_track",),
    "camera_status": ("camera_status",),
    "participant_group": ("participant_group",),
}


def _add(errors, condition, message):
    if not condition:
        errors.append(message)


def validate_metric_observation_set_link(*, metric_result, observation_set):
    """Validate that a Metric Observation Set is the exact sample payload of a Metric Result."""
    errors = []
    expected = (
        ("metric_result", metric_result, "metric_result"),
        ("observation_set", observation_set, "metric_observation_set"),
    )
    for name, artifact, artifact_type in expected:
        if not isinstance(artifact, dict):
            errors.append("%s must be an object" % name)
        elif artifact.get("artifact_type") != artifact_type:
            errors.append("%s.artifact_type must be %s" % (name, artifact_type))
    if errors:
        return errors

    ref = metric_result.get("observation_set_ref")
    _add(errors, isinstance(ref, dict),
         "Metric Result must reference its Metric Observation Set")
    if isinstance(ref, dict):
        _add(errors, ref.get("artifact_id") == observation_set.get("observation_set_id"),
             "Metric Result observation_set_ref ID does not match supplied Observation Set")
        _add(errors, ref.get("artifact_type") == "metric_observation_set",
             "Metric Result observation_set_ref must identify a metric_observation_set")
        _add(errors, ref.get("version") == observation_set.get("schema_version"),
             "Metric Result observation_set_ref version does not match Observation Set")

    for field in ("experiment_id", "run_id", "trial_id",
                  "dataset_snapshot_id", "split_manifest_id"):
        _add(errors, metric_result.get(field) == observation_set.get(field),
             "Metric Result and Observation Set %s mismatch" % field)

    for result_key, set_key, label in (
        ("metric_ref", "metric_ref", "Metric"),
        ("baseline_ref", "baseline_ref", "Baseline"),
        ("reference", "reference", "reference standard"),
    ):
        _add(errors, metric_result.get(result_key) == observation_set.get(set_key),
             "Metric Result and Observation Set %s reference mismatch" % label)

    sample_set = metric_result.get("evaluated_sample_set", {})
    _add(errors, sample_set.get("sample_unit") == observation_set.get("sample_unit"),
         "Metric Result and Observation Set sample_unit mismatch")
    _add(errors, sample_set.get("sample_count") == observation_set.get("observation_count"),
         "Metric Result sample_count does not match Observation Set observation_count")
    _add(errors, sample_set.get("sample_set_digest") == observation_set.get("sample_set_digest"),
         "Metric Result and Observation Set sample_set_digest mismatch")
    return errors


def _identity_key(record, key_fields):
    if not isinstance(record, dict):
        return None, "observation row must be an object"
    values = []
    for field in key_fields:
        if field not in record:
            return None, "observation row is missing identity field %s" % field
        value = record[field]
        if value is None or isinstance(value, (dict, list)):
            return None, "identity field %s must be a non-null scalar" % field
        values.append(value)
    try:
        hash(tuple(values))
    except TypeError:
        return None, "observation identity contains an unsupported value"
    return tuple(values), None


def _index_observations(records, key_fields, arm_id):
    errors = []
    indexed = {}
    if not isinstance(records, list):
        return {}, ["records for arm %s must be a list" % arm_id]
    for index, record in enumerate(records):
        key, error = _identity_key(record, key_fields)
        if error:
            errors.append("arm %s row %d: %s" % (arm_id, index, error))
            continue
        if key in indexed:
            errors.append("arm %s contains duplicate observation identity %r" % (arm_id, key))
            continue
        status = record.get("status")
        if status not in _VALID_OBSERVATION_STATUSES:
            errors.append("arm %s row %d has unsupported status" % (arm_id, index))
            continue
        value = record.get("value")
        if status == "valid":
            if (not isinstance(value, (int, float)) or isinstance(value, bool)
                    or not math.isfinite(value)):
                errors.append("arm %s row %d: valid observation requires a finite numeric value"
                              % (arm_id, index))
                continue
        elif value is not None:
            errors.append("arm %s row %d: non-valid observation must have a null value"
                          % (arm_id, index))
            continue
        indexed[key] = record
    return indexed, errors


def _stable_key_order(key):
    return json.dumps(key, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _extract_stratification(record, dimensions):
    values = {}
    for dimension in dimensions:
        fields = _STRATIFICATION_FIELDS.get(dimension)
        if fields is None:
            raise ValueError("unsupported stratification dimension: %s" % dimension)
        present = [field for field in fields if field in record]
        if len(present) > 1:
            observed = [record[field] for field in present]
            if any(value != observed[0] for value in observed[1:]):
                raise ValueError("conflicting aliases for stratification dimension %s"
                                 % dimension)
        value = record[present[0]] if present else None
        if isinstance(value, (dict, list)):
            raise ValueError("stratification value %s must be a scalar" % dimension)
        values[dimension] = value
    return values


def _pair_two_arms(*, reference_arm_id, candidate_arm_id, reference_records,
                   candidate_records, key_fields, matching_strategy,
                   unmatched_policy, stratification_dimensions=()):
    reference, errors = _index_observations(reference_records, key_fields, reference_arm_id)
    candidate, candidate_errors = _index_observations(
        candidate_records, key_fields, candidate_arm_id
    )
    errors.extend(candidate_errors)
    if errors:
        return {"status": "invalid", "errors": errors}

    reference_keys = set(reference)
    candidate_keys = set(candidate)
    common_keys = reference_keys & candidate_keys
    unmatched_reference = reference_keys - candidate_keys
    unmatched_candidate = candidate_keys - reference_keys

    if matching_strategy == "strict_identity" and (unmatched_reference or unmatched_candidate):
        errors.append("strict_identity requires identical observation identity sets")
    if unmatched_policy == "fail_comparison" and (unmatched_reference or unmatched_candidate):
        errors.append("unmatched observations violate fail_comparison policy")
    if matching_strategy not in ("strict_identity", "common_intersection"):
        errors.append("unsupported matching_strategy")
    if unmatched_policy not in ("fail_comparison", "report_unpaired"):
        errors.append("unsupported unmatched_policy")
    if errors:
        return {
            "status": "invalid", "errors": errors,
            "unmatched_reference_count": len(unmatched_reference),
            "unmatched_candidate_count": len(unmatched_candidate),
        }

    pairs = []
    counts = {
        "matched_sample_count": len(common_keys),
        "unmatched_reference_count": len(unmatched_reference),
        "unmatched_candidate_count": len(unmatched_candidate),
        "valid_pair_count": 0,
        "failed_reference_count": 0,
        "failed_candidate_count": 0,
        "excluded_reference_count": 0,
        "excluded_candidate_count": 0,
        "not_evaluated_reference_count": 0,
        "not_evaluated_candidate_count": 0,
        "invalid_reference_count": 0,
        "invalid_candidate_count": 0,
    }
    for key in sorted(common_keys, key=_stable_key_order):
        ref_row, cand_row = reference[key], candidate[key]
        ref_status, cand_status = ref_row["status"], cand_row["status"]
        for status, prefix in ((ref_status, "reference"), (cand_status, "candidate")):
            if status == "inference_failed":
                counts["failed_%s_count" % prefix] += 1
            elif status == "excluded":
                counts["excluded_%s_count" % prefix] += 1
            elif status == "not_evaluated":
                counts["not_evaluated_%s_count" % prefix] += 1
            elif status == "invalid":
                counts["invalid_%s_count" % prefix] += 1
        both_valid = ref_status == "valid" and cand_status == "valid"
        if both_valid:
            counts["valid_pair_count"] += 1
        try:
            reference_strata = _extract_stratification(ref_row, stratification_dimensions)
            candidate_strata = _extract_stratification(cand_row, stratification_dimensions)
        except ValueError as exc:
            errors.append("observation %r: %s" % (key, exc))
            continue
        if reference_strata != candidate_strata:
            errors.append("paired observation %r has mismatched stratification metadata"
                          % (key,))
            continue
        pairs.append({
            "identity": dict(zip(key_fields, key)),
            "stratification": reference_strata,
            "reference_value": ref_row.get("value"),
            "candidate_value": cand_row.get("value"),
            "reference_status": ref_status,
            "candidate_status": cand_status,
            "candidate_minus_reference": (
                cand_row["value"] - ref_row["value"] if both_valid else None
            ),
        })
    if errors:
        return {"status": "invalid", "errors": errors,
                "unmatched_reference_count": len(unmatched_reference),
                "unmatched_candidate_count": len(unmatched_candidate)}
    return {
        "status": "paired" if counts["valid_pair_count"] else "not_estimable",
        "errors": [],
        "reference_arm_id": reference_arm_id,
        "candidate_arm_id": candidate_arm_id,
        "counts": counts,
        "pairs": pairs,
    }


def pair_comparison_observations(*, comparison, observation_records_by_arm):
    """Pair every candidate arm against the single declared reference arm.

    observation_records_by_arm maps arm_id to the concatenated sample-level rows
    loaded from that arm's Metric Observation Set payloads. The function does
    not calculate confidence intervals, p-values or effect sizes.
    """
    if not isinstance(comparison, dict) or comparison.get("artifact_type") != "comparison":
        return {"status": "invalid", "errors": ["comparison must be a Comparison artifact"],
                "comparisons": []}
    pairing = comparison.get("pairing", {})
    failed_policy = pairing.get("failed_prediction_policy")
    if failed_policy != "retain_missing_and_report":
        return {
            "status": "invalid",
            "errors": [
                "failed_prediction_policy is not implemented: %s; supported policy is retain_missing_and_report"
                % failed_policy
            ],
            "comparisons": [],
        }
    arms = comparison.get("arms", [])
    key_fields = pairing.get("key_fields", [])
    if not isinstance(key_fields, list) or not key_fields:
        return {"status": "invalid", "errors": ["pairing.key_fields must be a non-empty list"],
                "comparisons": []}
    arm_ids = [a.get("arm_id") for a in arms if isinstance(a, dict)]
    if len(arm_ids) != len(arms) or len(set(arm_ids)) != len(arm_ids):
        return {"status": "invalid", "errors": ["Comparison arm IDs must be present and unique"],
                "comparisons": []}
    references = [a for a in arms if a.get("role") == "reference"]
    candidates = [a for a in arms if a.get("role") == "candidate"]
    if len(references) != 1 or not candidates:
        return {"status": "invalid", "errors": ["Comparison requires exactly one reference arm and at least one candidate"],
                "comparisons": []}
    missing = [arm_id for arm_id in arm_ids if arm_id not in observation_records_by_arm]
    if missing:
        return {"status": "invalid",
                "errors": ["Missing observation rows for arms: %s" % ", ".join(missing)],
                "comparisons": []}

    reference_id = references[0]["arm_id"]
    results = []
    errors = []
    for candidate in candidates:
        result = _pair_two_arms(
            reference_arm_id=reference_id,
            candidate_arm_id=candidate["arm_id"],
            reference_records=observation_records_by_arm[reference_id],
            candidate_records=observation_records_by_arm[candidate["arm_id"]],
            key_fields=key_fields,
            matching_strategy=pairing.get("matching_strategy"),
            unmatched_policy=pairing.get("unmatched_policy"),
            stratification_dimensions=comparison.get("stratification", {}).get(
                "dimensions", []
            ),
        )
        results.append(result)
        if result["status"] == "invalid":
            errors.extend(result.get("errors", []))
    return {
        "status": ("invalid" if errors else
                   "paired" if all(item["status"] == "paired" for item in results)
                   else "not_estimable"),
        "errors": errors,
        "comparisons": results,
    }



def validate_comparison_observation_bundle(*, comparison, metric_results_by_id,
                                           observation_sets_by_id):
    """Validate arm-to-result-to-observation-set references before reading payloads."""
    errors = []
    if not isinstance(comparison, dict) or comparison.get("artifact_type") != "comparison":
        return ["comparison must be a Comparison artifact"]
    arms = comparison.get("arms", [])
    context = comparison.get("evaluation_context", {})
    metric_ref = comparison.get("metric_ref", {})
    snapshot_id = context.get("dataset_snapshot_id")
    split_ids = set(context.get("split_manifest_ids", []))

    for arm in arms:
        arm_id = arm.get("arm_id", "<unknown>")
        result_ids = arm.get("metric_result_ids", [])
        observation_ids = arm.get("observation_set_ids", [])
        if len(result_ids) != len(observation_ids):
            errors.append("arm %s must provide one Observation Set for each Metric Result" % arm_id)
        if len(set(result_ids)) != len(result_ids):
            errors.append("arm %s contains duplicate Metric Result IDs" % arm_id)
        if len(set(observation_ids)) != len(observation_ids):
            errors.append("arm %s contains duplicate Observation Set IDs" % arm_id)

        seen_observation_ids = set()
        for result_id in result_ids:
            result = metric_results_by_id.get(result_id)
            if not isinstance(result, dict):
                errors.append("arm %s Metric Result %s is missing" % (arm_id, result_id))
                continue
            ref = result.get("observation_set_ref", {})
            observation_id = ref.get("artifact_id") if isinstance(ref, dict) else None
            if observation_id not in observation_ids:
                errors.append("arm %s Metric Result %s does not reference a listed Observation Set"
                              % (arm_id, result_id))
                continue
            seen_observation_ids.add(observation_id)
            observation_set = observation_sets_by_id.get(observation_id)
            if not isinstance(observation_set, dict):
                errors.append("arm %s Observation Set %s is missing" % (arm_id, observation_id))
                continue
            errors.extend(validate_metric_observation_set_link(
                metric_result=result, observation_set=observation_set
            ))
            _add(errors, result.get("result_id") == result_id,
                 "Metric Result mapping key does not match result_id")
            _add(errors, result.get("metric_ref") == metric_ref,
                 "Metric Result does not use the Comparison Metric")
            _add(errors, result.get("baseline_ref") == arm.get("baseline_ref"),
                 "Metric Result Baseline does not match its Comparison arm")
            _add(errors, result.get("run_id") == arm.get("run_id"),
                 "Metric Result Run does not match its Comparison arm")
            _add(errors, result.get("trial_id") in arm.get("trial_ids", []),
                 "Metric Result Trial is not listed in its Comparison arm")
            _add(errors, result.get("dataset_snapshot_id") == snapshot_id,
                 "Metric Result Dataset Snapshot does not match Comparison context")
            _add(errors, result.get("split_manifest_id") in split_ids,
                 "Metric Result Split Manifest is outside Comparison context")
        _add(errors, seen_observation_ids == set(observation_ids),
             "arm %s lists Observation Sets not linked by its Metric Results" % arm_id)
    return errors
