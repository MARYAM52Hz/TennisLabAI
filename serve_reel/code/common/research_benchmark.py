"""Scientific benchmark readiness checks across pinned research artifacts.

This module evaluates whether a comparison is interpretable under its declared
reference, metric, baselines, trials, dataset snapshot and split manifests.
It does not rank models or grant scientific/release approval.
"""


CHECK_SEVERITY = {
    "reference_type_compatibility": "critical",
    "reference_scope_compatibility": "critical",
    "coordinate_space_compatibility": "critical",
    "keypoint_mapping_compatibility": "critical",
    "reference_quality": "major",
    "reference_qualification": "critical",
    "reference_qualification_integrity": "critical",
    "reference_uncertainty": "major",
    "split_integrity": "critical",
    "participant_leakage": "critical",
    "test_partition_integrity": "critical",
    "baseline_applicability": "critical",
    "metric_validity": "critical",
    "metric_result_integrity": "critical",
    "dataset_snapshot_integrity": "critical",
    "sample_adequacy": "critical",
    "clustered_inference": "major",
    "stratification_coverage": "minor",
    "joint_view_coverage": "major",
    "robustness_coverage": "minor",
    "failure_accounting": "critical",
    "computation_provenance": "major",
}


def _ref_key(ref, id_field):
    if not isinstance(ref, dict):
        return None
    return (ref.get(id_field), ref.get("version"))


def _check(checks, check_id, status, details=None):
    checks.append({
        "check_id": check_id,
        "status": status,
        "severity": CHECK_SEVERITY[check_id],
        "evidence_refs": [],
        "details": details,
    })


def _decision(checks):
    critical_failed = any(c["severity"] == "critical" and c["status"] == "failed"
                          for c in checks)
    critical_unassessed = any(
        c["severity"] == "critical" and c["status"] == "not_assessed"
        for c in checks
    )
    major_failed = any(c["severity"] == "major" and c["status"] == "failed"
                        for c in checks)
    if critical_failed or major_failed:
        return "failed"
    if critical_unassessed:
        return "pending"
    if any(c["status"] in {"warning", "not_assessed", "failed"} for c in checks):
        return "passed_with_limitations"
    return "passed"


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def validate_benchmark_bundle(*, comparison, metric, baselines_by_ref,
                              metric_results_by_id, dataset_snapshot,
                              split_manifests_by_id, trials_by_id,
                              reference_standard, sample_design,
                              validation_id, created_at, validator_repository,
                              validator_commit, validator_version="0.1.0",
                              limitations=None, reference_qualification=None):
    """Build a Benchmark Validation record and fail closed on critical gaps.

    Mapping keys are exact '<artifact_id>@<version>' for baselines. Metric
    Results, Trials and Split Manifests are keyed by their artifact IDs.
    """
    if not isinstance(comparison, dict) or comparison.get("artifact_type") != "comparison":
        raise ValueError("comparison must be a Comparison artifact")
    if not isinstance(metric, dict) or metric.get("artifact_type") != "metric":
        raise ValueError("metric must be a Metric artifact")
    if not isinstance(reference_standard, dict):
        raise ValueError("reference_standard manifest is required")
    if not isinstance(sample_design, dict):
        raise ValueError("sample_design must be an explicit object")
    for value, name in ((validation_id, "validation_id"),
                        (created_at, "created_at"),
                        (validator_repository, "validator_repository"),
                        (validator_commit, "validator_commit"),
                        (validator_version, "validator_version")):
        if not _nonempty(value):
            raise ValueError("%s must be non-empty" % name)

    checks = []
    errors = []
    warnings = []
    metric_ref = comparison.get("metric_ref", {})
    metric_matches = metric_ref == {
        "metric_id": metric.get("metric_id"), "version": metric.get("version")
    }
    _check(checks, "metric_validity", "passed" if metric_matches else "failed",
           "Comparison and supplied Metric must pin the exact same ID and version.")
    if not metric_matches:
        errors.append("Comparison Metric reference mismatch")

    ref_type = reference_standard.get("type")
    ref_version = reference_standard.get("version")
    ref_id = reference_standard.get("reference_id")
    metric_ref_policy = metric.get("reference_standard", {})
    accepted = metric_ref_policy.get("accepted_types", [])
    ref_compatible = (
        ref_type in accepted if metric_ref_policy.get("required", True)
        else (ref_type in accepted or ref_type == "none")
    )
    _check(checks, "reference_type_compatibility",
           "passed" if ref_compatible else "failed",
           "Reference type must be accepted by the exact Metric version.")
    if not ref_compatible:
        errors.append("Reference type is not accepted by Metric")

    expected_space = metric.get("input_requirements", {}).get("coordinate_space")
    actual_space = reference_standard.get("coordinate_space")
    space_compatible = expected_space == actual_space
    _check(checks, "coordinate_space_compatibility",
           "passed" if space_compatible else "failed",
           "Metric requires %r; reference declares %r." % (expected_space, actual_space))
    if not space_compatible:
        errors.append("Reference coordinate space is incompatible with Metric")

    supported = set(reference_standard.get("supported_quantities") or [])
    metric_quantity = metric.get("metric_id")
    metric_algorithm = metric.get("definition", {}).get("algorithm")
    scope_ok = bool({metric_quantity, metric_algorithm} & supported)
    if ref_type in {"human_verified_2d", "adjudicated_2d"}:
        scope_ok = scope_ok or "keypoint_2d_localization" in supported
        if expected_space != "original_image_pixels":
            scope_ok = False
    elif ref_type in {"motion_capture_3d", "validated_3d_reference"}:
        scope_ok = scope_ok and actual_space == "world_3d"
    elif ref_type == "synchronized_imu_for_defined_quantity":
        scope_ok = (
            scope_ok and actual_space == "sensor_frame"
            and reference_standard.get("calibration_status") == "passed"
            and reference_standard.get("synchronization_status") == "passed"
            and _nonempty(reference_standard.get("sensor_placement"))
        )
    _check(checks, "reference_scope_compatibility",
           "passed" if scope_ok else "failed",
           "Reference must explicitly support the quantity and scope evaluated by the Metric.")
    if not scope_ok:
        errors.append("Reference does not support the Metric quantity or scope")

    if ref_type in {"human_verified_2d", "adjudicated_2d"}:
        quality_ok = (
            reference_standard.get("adjudication_status") in
            {"single_reviewed", "double_reviewed", "adjudicated"}
            and isinstance(reference_standard.get("annotator_count"), int)
            and reference_standard.get("annotator_count", 0) >= 1
            and _nonempty(reference_standard.get("keypoint_schema_id"))
        )
    elif ref_type in {"motion_capture_3d", "validated_3d_reference"}:
        quality_ok = reference_standard.get("calibration_status") == "passed"
    elif ref_type == "synchronized_imu_for_defined_quantity":
        quality_ok = (
            reference_standard.get("calibration_status") == "passed"
            and reference_standard.get("synchronization_status") == "passed"
            and _nonempty(reference_standard.get("sensor_placement"))
        )
    else:
        quality_ok = ref_type != "none" and bool(reference_standard.get("limitations") is not None)
    _check(checks, "reference_quality",
           "passed" if quality_ok else "not_assessed",
           "Reference review/adjudication or measurement calibration evidence is required.")
    if not quality_ok:
        warnings.append("Reference quality evidence is incomplete")

    qualification_status = "not_applicable"
    qualification_ok = True
    qualification_details = "Non-human reference modality; human annotation qualification does not apply."
    if ref_type in {"human_verified_2d", "adjudicated_2d"}:
        qualification_ok = False
        qualification_status = "not_assessed"
        qualification_details = "A versioned, scope-matched Reference Standard Qualification artifact is required."
        if isinstance(reference_qualification, dict):
            qref = reference_standard.get("qualification_ref") or {}
            qstatus = reference_qualification.get("qualification", {}).get("status")
            qstandard = reference_qualification.get("reference_standard", {})
            metric_is_keypoint_2d = (
                metric.get("metric_family") == "spatial_accuracy"
                and "keypoint_2d_localization" in supported
            )
            exact_ref = (
                reference_qualification.get("artifact_type") == "reference_standard_qualification"
                and qref.get("artifact_id") == reference_qualification.get("qualification_id")
                and qref.get("version") == qstandard.get("version")
                and reference_standard.get("qualification_status") == qstatus
                and qstandard.get("reference_id") == ref_id
                and qstandard.get("version") == ref_version
            )
            snapshot_match = (
                qstandard.get("source_dataset_snapshot_id")
                == comparison.get("evaluation_context", {}).get("dataset_snapshot_id")
            )
            schema_match = (
                not metric_is_keypoint_2d
                or qstandard.get("keypoint_schema_id") == reference_standard.get("keypoint_schema_id")
            )
            scope_match = (
                not metric_is_keypoint_2d
                or ("keypoints_2d" in qstandard.get("scope", [])
                    and "keypoint_2d_localization" in qstandard.get("supported_quantities", []))
            )
            if qstatus == "not_qualified":
                qualification_status = "failed"
                qualification_details = "The linked human reference qualification explicitly rejected this reference."
            elif qstatus not in {"qualified", "qualified_with_limitations"}:
                qualification_status = "not_assessed"
                qualification_details = "The linked human reference qualification is not complete."
            elif not (exact_ref and snapshot_match and schema_match and scope_match):
                qualification_status = "failed"
                qualification_details = "Reference ID/version, source Snapshot, keypoint schema or qualified scope does not match."
            elif qstatus == "qualified_with_limitations":
                qualification_ok = True
                qualification_status = "warning"
                qualification_details = "Reference is qualified with limitations; interpretation must retain its declared scope and limitations."
                warnings.extend(reference_qualification.get("qualification", {}).get("limitations", []))
            else:
                qualification_ok = True
                qualification_status = "passed"
                qualification_details = "Exact reference ID/version, source Snapshot, keypoint schema and qualified scope match."
        if qualification_status == "failed":
            errors.append("Human Reference Standard Qualification failed or does not match the benchmark scope")
        elif qualification_status == "not_assessed":
            warnings.append("Human Reference Standard Qualification is missing or incomplete")
    _check(checks, "reference_qualification", qualification_status, qualification_details)

    qualification_integrity_status = "not_applicable"
    qualification_integrity_details = "Non-human reference modality; human annotation integrity does not apply."
    if ref_type in {"human_verified_2d", "adjudicated_2d"}:
        qualification_integrity_status = "not_assessed"
        qualification_integrity_details = "Human qualification internals have not been supplied."
        if isinstance(reference_qualification, dict) and qualification_status in {"passed", "warning"}:
            qstatus = reference_qualification.get("qualification", {}).get("status")
            annotators = {
                item.get("annotator_id") for item in reference_qualification.get("annotators", [])
                if isinstance(item, dict) and _nonempty(item.get("annotator_id"))
            }
            annotation_sets = reference_qualification.get("annotation_sets", [])
            set_annotators = [
                item.get("annotator_id") for item in annotation_sets if isinstance(item, dict)
            ]
            independent_sets_ok = (
                len(annotation_sets) >= 2
                and len(set(set_annotators)) >= 2
                and set(set_annotators).issubset(annotators)
                and all(item.get("independent") is True
                        and item.get("blinded_to_other_annotations") is True
                        for item in annotation_sets)
            )
            analysis = reference_qualification.get("agreement_analysis", {})
            adjudication = reference_qualification.get("adjudication", {})
            uncertainty = reference_qualification.get("uncertainty_assessment", {})
            criteria = reference_qualification.get("acceptance_criteria", [])
            limited = qstatus == "qualified_with_limitations"
            allowed_outcomes = (
                {"met", "not_applicable", "not_met", "not_assessed"}
                if limited else {"met", "not_applicable"}
            )
            criteria_ok = bool(criteria) and all(
                item.get("predeclared") is True
                and item.get("outcome") in allowed_outcomes
                for item in criteria
            )
            analysis_ok = (
                analysis.get("status") in {"completed", "partial"} and bool(analysis.get("measures"))
                if limited else analysis.get("status") == "completed" and bool(analysis.get("measures"))
            )
            adjudication_ok = (
                adjudication.get("status") in {"completed", "partial", "not_required"}
                if limited else adjudication.get("status") in {"completed", "not_required"}
            )
            uncertainty_ok = (
                uncertainty.get("status") in {"assessed", "partially_assessed"}
                if limited else uncertainty.get("status") == "assessed"
            )
            integrity_ok = (
                independent_sets_ok
                and reference_qualification.get("sampling", {}).get("double_annotated_count", 0) > 0
                and analysis_ok and adjudication_ok and criteria_ok and uncertainty_ok
            )
            if not integrity_ok:
                qualification_integrity_status = "failed"
                qualification_integrity_details = (
                    "Qualification must contain at least two distinct, independent and mutually blinded annotators, "
                    "completed agreement analysis, adjudication disposition, predeclared met criteria and assessed uncertainty."
                )
                errors.append("Human Reference Standard Qualification integrity checks failed")
            elif qstatus == "qualified_with_limitations":
                qualification_integrity_status = "warning"
                qualification_integrity_details = "Qualification artifact is structurally complete but explicitly limited."
            else:
                qualification_integrity_status = "passed"
                qualification_integrity_details = "Independent annotation, agreement, adjudication, acceptance criteria and uncertainty evidence are present."
    _check(checks, "reference_qualification_integrity",
           qualification_integrity_status, qualification_integrity_details)

    uncertainty_ok = _nonempty(reference_standard.get("uncertainty_description"))
    _check(checks, "reference_uncertainty",
           "passed" if uncertainty_ok else "warning",
           "Reference uncertainty or its assessment status should be documented.")
    if not uncertainty_ok:
        warnings.append("Reference uncertainty is not described")

    snapshot_id = comparison.get("evaluation_context", {}).get("dataset_snapshot_id")
    snapshot_ok = (
        isinstance(dataset_snapshot, dict)
        and dataset_snapshot.get("artifact_type") == "dataset_snapshot"
        and dataset_snapshot.get("dataset_snapshot_id") == snapshot_id
    )
    _check(checks, "dataset_snapshot_integrity", "passed" if snapshot_ok else "failed",
           "Dataset Snapshot must exactly match Comparison evaluation context.")
    if not snapshot_ok:
        errors.append("Dataset Snapshot mismatch")

    records = {
        record.get("record_id"): record
        for record in (dataset_snapshot or {}).get("records", [])
        if isinstance(record, dict) and record.get("record_id") is not None
    }
    snapshot_record_ids = set(records)
    partition_id = comparison.get("evaluation_context", {}).get("partition_id")
    split_ids = comparison.get("evaluation_context", {}).get("split_manifest_ids", [])
    split_ok = bool(split_ids)
    leakage_ok = True
    partition_ok = True
    participant_overlap_total = 0
    participant_grouping_ok = True
    for split_id in split_ids:
        split = (split_manifests_by_id or {}).get(split_id)
        if not isinstance(split, dict):
            split_ok = False
            leakage_ok = False
            partition_ok = False
            participant_grouping_ok = False
            errors.append("Missing Split Manifest: %s" % split_id)
            continue
        if (split.get("split_manifest_id") != split_id
                or split.get("dataset_snapshot_id") != snapshot_id):
            split_ok = False
            errors.append("Split Manifest context mismatch: %s" % split_id)
        leakage = split.get("leakage_checks", {})
        if leakage.get("validation_status") != "passed":
            leakage_ok = False
        partitions = split.get("partitions", [])
        partition_ids = [part.get("partition_id") for part in partitions]
        if len(partition_ids) != len(set(partition_ids)):
            partition_ok = False
        selected = next((p for p in partitions
                         if p.get("partition_id") == partition_id), None)
        if selected is None:
            partition_ok = False
        else:
            selected_ids = selected.get("record_ids", [])
            if any(record_id not in snapshot_record_ids for record_id in selected_ids):
                partition_ok = False

        assigned_ids = []
        for part in partitions:
            ids = part.get("record_ids", [])
            if not isinstance(ids, list):
                partition_ok = False
                continue
            assigned_ids.extend(ids)
        if (len(assigned_ids) != len(set(assigned_ids))
                or set(assigned_ids) != snapshot_record_ids):
            partition_ok = False

        train = next((p for p in partitions if p.get("partition_id") == "train"), None)
        test = next((p for p in partitions if p.get("partition_id") == "test"), None)
        grouping_keys = split.get("grouping_keys", [])
        if train is None or test is None or "participant_id" not in grouping_keys:
            participant_grouping_ok = False
            continue
        train_participants = {
            records[rid].get("group_keys", {}).get("participant_id")
            for rid in train.get("record_ids", [])
            if rid in records and records[rid].get("group_keys", {}).get("participant_id") is not None
        }
        test_participants = {
            records[rid].get("group_keys", {}).get("participant_id")
            for rid in test.get("record_ids", [])
            if rid in records and records[rid].get("group_keys", {}).get("participant_id") is not None
        }
        participant_overlap_total += len(train_participants & test_participants)
        _check(checks, "split_integrity", "passed" if split_ok else "failed",
           "All declared Split Manifests must bind to the exact Dataset Snapshot.")
    _check(checks, "test_partition_integrity",
           "passed" if partition_ok else "failed",
           "The selected partition must exist, contain snapshot records and have no cross-partition record duplication.")
    if not split_ok or not leakage_ok or not partition_ok:
        errors.append("Split integrity or leakage validation failed")

    participant_ids_by_partition = {}
    for split_id in split_ids:
        split = (split_manifests_by_id or {}).get(split_id, {})
        for part in split.get("partitions", []):
            ids = participant_ids_by_partition.setdefault(part.get("partition_id"), set())
            for record_id in part.get("record_ids", []):
                group_keys = records.get(record_id, {}).get("group_keys", {})
                participant = group_keys.get("participant_id")
                if participant is not None:
                    ids.add(participant)
    train_test_overlap = len(
        participant_ids_by_partition.get("train", set())
        & participant_ids_by_partition.get("test", set())
    )
    declared_overlap = sample_design.get("train_test_overlap_count")
    declared_disjoint = sample_design.get("participant_disjoint")
    if declared_overlap != train_test_overlap:
        errors.append("Declared train/test participant overlap count does not match Snapshot/Split")
    participant_disjoint_ok = (
        train_test_overlap == 0 and declared_overlap == 0
        and declared_disjoint is True
        and all("participant_id" in (split_manifests_by_id or {}).get(sid, {}).get("grouping_keys", [])
                for sid in split_ids)
    )
    participant_leakage_ok = leakage_ok and participant_disjoint_ok
    _check(checks, "participant_leakage",
           "passed" if participant_leakage_ok else "failed",
           "Every Split Manifest leakage check must pass; participant-disjoint generalization also requires participant_id grouping and zero observed train/test overlap.")
    if not participant_disjoint_ok:
        errors.append("Participant leakage or participant-disjoint declaration failed")

    baseline_ok = True
    baseline_context_unassessed = False
    keypoint_mapping_ok = True
    result_integrity_ok = True
    failure_accounting_ok = True
    provenance_ok = (
        comparison.get("status") == "computed"
        and _nonempty(comparison.get("computation", {}).get("code_repository"))
        and _nonempty(comparison.get("computation", {}).get("code_commit"))
    )
    result_ids_seen = set()
    arm_observation_counts = {}
    for arm in comparison.get("arms", []):
        baseline_ref = arm.get("baseline_ref", {})
        baseline = (baselines_by_ref or {}).get(
            "%s@%s" % (baseline_ref.get("baseline_id"), baseline_ref.get("version"))
        )
        if not isinstance(baseline, dict):
            baseline_ok = False
            errors.append("Missing exact Baseline for arm %s" % arm.get("arm_id"))
            continue
        baseline_keypoint = baseline.get("output_contract", {}).get("keypoint_schema_id")
        reference_keypoint = reference_standard.get("keypoint_schema_id")
        if reference_keypoint and baseline_keypoint and reference_keypoint != baseline_keypoint:
            keypoint_mapping_ok = False
        applicability = baseline.get("applicability", {})
        for trial_id in arm.get("trial_ids", []):
            trial = (trials_by_id or {}).get(trial_id)
            if not isinstance(trial, dict):
                baseline_ok = False
                errors.append("Missing Trial %s" % trial_id)
                continue
            condition = trial.get("condition", {})
            field_map = {
                "views": ("view",),
                "serve_phases": ("serve_phase", "phase"),
                "acquisition_tracks": ("acquisition_track",),
                "camera_statuses": ("camera_status",),
            }
            for app_field, context_fields in field_map.items():
                allowed = applicability.get(app_field)
                actual = next((condition.get(f) for f in context_fields if condition.get(f) is not None), None)
                if allowed and "all" not in allowed and actual is not None and actual not in allowed:
                    baseline_ok = False
                    errors.append("Baseline %s is not applicable to Trial %s (%s=%s)" %
                                  (baseline_ref.get("baseline_id"), trial_id, app_field, actual))
                elif allowed and "all" not in allowed and actual is None:
                    baseline_ok = False
                    baseline_context_unassessed = True
                    warnings.append("Trial %s lacks applicability context for %s" % (trial_id, app_field))
            if trial.get("partition_id") != partition_id:
                result_integrity_ok = False
            if trial.get("split_manifest_id") not in split_ids:
                result_integrity_ok = False
        arm_observation_counts[arm.get("arm_id")] = 0
        for result_id in arm.get("metric_result_ids", []):
            result_ids_seen.add(result_id)
            result = (metric_results_by_id or {}).get(result_id)
            if not isinstance(result, dict):
                result_integrity_ok = False
                errors.append("Missing Metric Result %s" % result_id)
                continue
            if result.get("metric_ref") != metric_ref:
                result_integrity_ok = False
            if result.get("baseline_ref") != baseline_ref:
                result_integrity_ok = False
            if result.get("trial_id") not in arm.get("trial_ids", []):
                result_integrity_ok = False
            if result.get("run_id") != arm.get("run_id"):
                result_integrity_ok = False
            if result.get("dataset_snapshot_id") != snapshot_id:
                result_integrity_ok = False
            if result.get("split_manifest_id") not in split_ids:
                result_integrity_ok = False
            if result.get("reference", {}).get("type") != ref_type:
                result_integrity_ok = False
            if result.get("reference", {}).get("version") != ref_version:
                result_integrity_ok = False
            if result.get("reference", {}).get("artifact_id") not in (None, ref_id):
                result_integrity_ok = False
            if result.get("result", {}).get("unit") != metric.get("unit"):
                result_integrity_ok = False
            sample_count = result.get("evaluated_sample_set", {}).get("sample_count")
            if isinstance(sample_count, int) and sample_count >= 0:
                arm_observation_counts[arm.get("arm_id")] += sample_count
            outcome = result.get("result", {})
            counts = [outcome.get("valid_count"), outcome.get("excluded_count"),
                      outcome.get("not_evaluated_count")]
            if (not isinstance(sample_count, int) or any(
                    not isinstance(value, int) or value < 0 for value in counts)
                    or sum(counts) != sample_count):
                failure_accounting_ok = False
            if result.get("status") != "computed":
                result_integrity_ok = False
            computation = result.get("computation", {})
            if not _nonempty(computation.get("code_repository")) or not _nonempty(computation.get("code_commit")):
                provenance_ok = False
    _check(checks, "baseline_applicability",
           "failed" if not baseline_ok else ("not_assessed" if baseline_context_unassessed else "passed"),
           "Every arm Baseline must support each referenced Trial condition.")
    _check(checks, "keypoint_mapping_compatibility",
           "passed" if keypoint_mapping_ok else "failed",
           "Reference and Baseline output keypoint schema IDs must match.")
    _check(checks, "metric_result_integrity", "passed" if result_integrity_ok else "failed",
           "Metric Results must pin the Comparison Metric, Baseline, Snapshot, Split and reference.")
    _check(checks, "failure_accounting", "passed" if failure_accounting_ok else "failed",
           "valid + excluded + not-evaluated counts must equal the evaluated sample count.")
    _check(checks, "computation_provenance", "passed" if provenance_ok else "not_assessed",
           "Each computed Metric Result must pin its computation repository and commit.")
    if not baseline_ok:
        errors.append("Baseline applicability or Trial linkage failed")
    if not keypoint_mapping_ok:
        errors.append("Keypoint schema mismatch")
    if not result_integrity_ok:
        errors.append("Metric Result linkage or computed status invalid")
    if not failure_accounting_ok:
        errors.append("Metric Result sample accounting mismatch")
    if not provenance_ok:
        warnings.append("Metric Result computation provenance incomplete")

    selected_record_ids = set()
    for split_id in split_ids:
        split = (split_manifests_by_id or {}).get(split_id, {})
        selected = next((p for p in split.get("partitions", [])
                         if p.get("partition_id") == partition_id), None)
        if selected:
            selected_record_ids.update(selected.get("record_ids", []))
    selected_participants = {
        records[rid].get("group_keys", {}).get("participant_id")
        for rid in selected_record_ids if rid in records
        and records[rid].get("group_keys", {}).get("participant_id") is not None
    }
    selected_serves = {
        records[rid].get("group_keys", {}).get("serve_id")
        for rid in selected_record_ids if rid in records
        and records[rid].get("group_keys", {}).get("serve_id") is not None
    }
    sample_counts_match = (
        sample_design.get("participant_count") == len(selected_participants)
        and sample_design.get("serve_count") == len(selected_serves)
        and bool(arm_observation_counts)
        and all(count == sample_design.get("observation_count")
                for count in arm_observation_counts.values())
        and len(set(arm_observation_counts.values())) == 1
    )
    minimum = sample_design.get("minimum_participants_per_stratum")
    strata = sample_design.get("strata", [])
    sparse = [s for s in strata if s.get("status") == "sparse" or (
        isinstance(minimum, int) and s.get("participant_count", 0) < minimum
    )]
    _check(checks, "sample_adequacy",
           "failed" if not sample_counts_match else ("warning" if sparse else "passed"),
           "Participant/serve counts must match the selected Snapshot partition; sparse strata remain visible and cannot support confirmatory subgroup claims.")
    if sparse:
        warnings.append("One or more strata are below the declared participant minimum")
    if not sample_counts_match:
        errors.append("Declared participant/serve counts do not match selected partition records")

    independent_unit = comparison.get("analysis_plan", {}).get("resampling_unit")
    clustered_ok = (
        independent_unit == "participant"
        and sample_design.get("independent_unit") == "participant"
    )
    _check(checks, "clustered_inference",
           "passed" if clustered_ok else "warning",
           "Participant-clustered inference is expected for claims over unseen players.")
    if not clustered_ok:
        warnings.append("Inference is not participant-clustered")

    declared_dimensions = set(comparison.get("stratification", {}).get("dimensions", []))
    metric_dimensions = set(metric.get("stratification_dimensions", []))
    stratification_ok = declared_dimensions.issubset(metric_dimensions) if metric_dimensions else False
    _check(checks, "stratification_coverage",
           "passed" if stratification_ok else "warning",
           "Comparison strata should be supported by the exact Metric definition.")
    if not stratification_ok:
        warnings.append("Comparison includes undeclared or unsupported Metric strata")

    pose_keypoint_metric = (
        metric.get("metric_family") == "spatial_accuracy"
        and comparison.get("pairing", {}).get("sample_unit") == "keypoint_observation"
    )
    joint_view_ok = (
        not pose_keypoint_metric
        or {"joint", "view"}.issubset(declared_dimensions)
    )
    _check(checks, "joint_view_coverage",
           "passed" if joint_view_ok else "warning",
           "Pose keypoint benchmarks should preserve overall, per-joint and per-view estimates.")
    if not joint_view_ok:
        warnings.append("Joint/view stratification is incomplete")

    robustness_dimensions = {
        "video_quality", "blur_level", "occlusion_level",
        "acquisition_track", "camera_status",
    }
    robustness_ok = bool(declared_dimensions & robustness_dimensions)
    _check(checks, "robustness_coverage",
           "passed" if robustness_ok else "warning",
           "Robustness analysis should stratify by recording quality and acquisition conditions.")
    if not robustness_ok:
        warnings.append("No declared recording-condition robustness strata")

    status = _decision(checks)
    report = {
        "artifact_type": "benchmark_validation",
        "schema_version": "1.0.0",
        "validation_id": validation_id,
        "created_at": created_at,
        "validator": {
            "repository": validator_repository,
            "commit": validator_commit,
            "version": validator_version,
        },
        "target": {
            "comparison_ref": {
                "artifact_id": comparison.get("comparison_id"),
                "version": comparison.get("schema_version"),
            },
            "metric_ref": {
                "artifact_id": metric.get("metric_id"),
                "version": metric.get("version"),
            },
            "dataset_snapshot_id": snapshot_id,
            "partition_id": partition_id,
            "split_manifest_ids": list(split_ids),
        },
        "reference_standard": dict(reference_standard),
        "sample_design": dict(sample_design),
        "checks": checks,
        "decision": {
            "status": status,
            "criteria": [
                "Critical failed checks block benchmark interpretation.",
                "Missing critical evidence is never treated as a pass.",
                "Passing this gate does not establish model superiority or release approval.",
            ],
            "reviewer_id": None,
            "reviewed_at": None,
        },
        "limitations": list(limitations or []) + errors + warnings,
    }
    return {"report": report, "errors": errors, "warnings": warnings}
