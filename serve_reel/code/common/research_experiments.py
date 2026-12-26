"""Cross-artifact validation for research experiment management.

JSON Schema validates each artifact independently. These helpers validate
references and invariants spanning Experiment, Protocol, Dataset Snapshot,
Split Manifests, Run and Trial records. They do not make scientific approval
decisions.
"""

RUN_TRANSITIONS = {
    "queued": {"running", "blocked", "cancelled"},
    "blocked": {"queued", "cancelled"},
    "running": {"completed", "failed", "cancelled", "retry_wait"},
    "retry_wait": {"queued", "cancelled"},
    "completed": set(),
    "failed": set(),
    "cancelled": set(),
}


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def validate_run_transition(previous_status, next_status):
    """Raise ValueError when a Run status transition is not permitted."""
    if previous_status not in RUN_TRANSITIONS:
        raise ValueError("unknown previous Run status: %r" % previous_status)
    if next_status not in RUN_TRANSITIONS:
        raise ValueError("unknown next Run status: %r" % next_status)
    if next_status not in RUN_TRANSITIONS[previous_status]:
        raise ValueError(
            "invalid Run status transition: %s -> %s"
            % (previous_status, next_status)
        )
    return True


def _validate_split_manifest(split, snapshot, errors):
    split_id = split.get("split_manifest_id", "<unknown>")
    if split.get("dataset_snapshot_id") != snapshot.get("dataset_snapshot_id"):
        errors.append("split %s belongs to a different dataset snapshot" % split_id)

    records = snapshot.get("records", [])
    record_ids = [item.get("record_id") for item in records]
    if len(record_ids) != len(set(record_ids)):
        errors.append("snapshot contains duplicate record_id values")
    snapshot_ids = set(record_ids)

    partitions = split.get("partitions", [])
    partition_ids = [item.get("partition_id") for item in partitions]
    if len(partition_ids) != len(set(partition_ids)):
        errors.append("split %s contains duplicate partition_id values" % split_id)

    assigned = []
    record_partition = {}
    for partition in partitions:
        partition_id = partition.get("partition_id")
        for record_id in partition.get("record_ids", []):
            assigned.append(record_id)
            if record_id in record_partition:
                errors.append(
                    "record %s is assigned to multiple partitions in %s"
                    % (record_id, split_id)
                )
            else:
                record_partition[record_id] = partition_id
            if record_id not in snapshot_ids:
                errors.append(
                    "split %s references record outside snapshot: %s"
                    % (split_id, record_id)
                )

    if set(assigned) != snapshot_ids:
        missing = sorted(snapshot_ids - set(assigned))
        errors.append(
            "split %s does not cover all snapshot records; missing=%s"
            % (split_id, missing)
        )

    group_values = {}
    record_by_id = {item.get("record_id"): item for item in records}
    for record_id, partition_id in record_partition.items():
        values = record_by_id.get(record_id, {}).get("group_keys", {})
        for key in split.get("grouping_keys", []):
            value = values.get(key)
            if not _nonempty(value):
                errors.append(
                    "record %s in split %s lacks grouping key %s"
                    % (record_id, split_id, key)
                )
                continue
            previous = group_values.get((key, value))
            if previous is not None and previous != partition_id:
                errors.append(
                    "group leakage in split %s for %s=%s across %s and %s"
                    % (split_id, key, value, previous, partition_id)
                )
            else:
                group_values[(key, value)] = partition_id

    if split.get("leakage_checks", {}).get("validation_status") != "passed":
        errors.append("split %s leakage checks must be passed" % split_id)


def validate_experiment_bundle(*, experiment, protocol, snapshot,
                               split_manifests, run, trials):
    """Return cross-artifact consistency errors for one experiment Run.

    A Run may reference multiple Split Manifests (for example, one per
    cross-validation fold). Each Trial binds to the exact manifest it used.
    JSON Schema validation should be performed before calling this function.
    """
    errors = []
    for name, artifact, expected_type in (
        ("experiment", experiment, "experiment"),
        ("protocol", protocol, "experiment_protocol"),
        ("snapshot", snapshot, "dataset_snapshot"),
        ("run", run, "run"),
    ):
        if not isinstance(artifact, dict):
            errors.append("%s must be an object" % name)
        elif artifact.get("artifact_type") != expected_type:
            errors.append("%s.artifact_type must be %s" % (name, expected_type))
    if errors:
        return errors

    if protocol.get("experiment_id") != experiment.get("experiment_id"):
        errors.append("protocol belongs to a different experiment")
    if run.get("experiment_id") != experiment.get("experiment_id"):
        errors.append("run belongs to a different experiment")
    if run.get("protocol_version") != protocol.get("protocol_version"):
        errors.append("run protocol_version does not match supplied protocol")
    if run.get("dataset_snapshot_id") != snapshot.get("dataset_snapshot_id"):
        errors.append("run dataset_snapshot_id does not match supplied snapshot")

    prereg = protocol.get("preregistration", {})
    if protocol.get("protocol_status") == "frozen":
        for field in (
            "primary_outcomes_locked",
            "split_locked",
            "analysis_plan_locked",
        ):
            if prereg.get(field) is not True:
                errors.append("frozen protocol requires %s=true" % field)
        if prereg.get("test_results_accessed_before_freeze") is True:
            errors.append(
                "protocol accessed test results before freeze; confirmatory status is compromised"
            )

    split_manifests = split_manifests or []
    split_ids = [item.get("split_manifest_id") for item in split_manifests]
    if len(split_ids) != len(set(split_ids)):
        errors.append("duplicate Split Manifest IDs supplied")
    if set(run.get("split_manifest_ids", [])) != set(split_ids):
        errors.append("Run split_manifest_ids do not match supplied Split Manifests")
    split_by_id = {item.get("split_manifest_id"): item for item in split_manifests}
    for split in split_manifests:
        if split.get("artifact_type") != "split_manifest":
            errors.append("supplied Split Manifest has invalid artifact_type")
            continue
        _validate_split_manifest(split, snapshot, errors)

    trials = trials or []
    trial_ids = [item.get("trial_id") for item in trials]
    if len(trial_ids) != len(set(trial_ids)):
        errors.append("duplicate trial_id values supplied")
    if set(run.get("trial_ids", [])) != set(trial_ids):
        errors.append("Run trial_ids do not match supplied Trial artifacts")
    indices = [item.get("trial_index") for item in trials]
    if len(indices) != len(set(indices)):
        errors.append("duplicate trial_index values within Run")
    for trial in trials:
        if trial.get("artifact_type") != "trial":
            errors.append("supplied Trial has invalid artifact_type")
            continue
        if trial.get("run_id") != run.get("run_id"):
            errors.append("Trial %s belongs to a different Run" % trial.get("trial_id"))
        split_id = trial.get("split_manifest_id")
        if split_id not in split_by_id:
            errors.append(
                "Trial %s references an unavailable Split Manifest"
                % trial.get("trial_id")
            )
            continue
        split = split_by_id[split_id]
        if split.get("split_strategy") == "cross_validation":
            if trial.get("fold_id") != split.get("fold_id"):
                errors.append(
                    "Trial %s fold_id does not match its Split Manifest"
                    % trial.get("trial_id")
                )

    if run.get("retry_of_run_id") == run.get("run_id"):
        errors.append("Run cannot retry itself")
    if run.get("status") == "completed":
        if not run.get("outputs"):
            errors.append("completed Run must reference at least one output artifact")
        if not run.get("started_at") or not run.get("completed_at"):
            errors.append("completed Run requires started_at and completed_at")
        if run.get("failure") is not None:
            errors.append("completed Run cannot contain failure details")
    if run.get("status") == "failed" and not run.get("failure"):
        errors.append("failed Run must include failure details")
    return errors
