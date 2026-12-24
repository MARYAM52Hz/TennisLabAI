"""Cross-artifact validation for research experiment management.

JSON Schema validates each artifact independently. These helpers validate
references and invariants spanning Experiment, Protocol, Snapshot, Split, Run
and Trial records. They do not make scientific approval decisions.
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


def validate_experiment_bundle(*, experiment, protocol, snapshot, split, run, trials):
    """Return all cross-artifact consistency errors for one experiment execution.

    The caller should run JSON Schema validation first. This function checks
    foreign-key-like references, exact split coverage, declared group leakage
    constraints, and Run/Trial linkage. It never mutates input artifacts.
    """
    errors = []

    for name, artifact, expected_type in (
        ("experiment", experiment, "experiment"),
        ("protocol", protocol, "experiment_protocol"),
        ("snapshot", snapshot, "dataset_snapshot"),
        ("split", split, "split_manifest"),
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

    if split.get("dataset_snapshot_id") != snapshot.get("dataset_snapshot_id"):
        errors.append("split manifest belongs to a different dataset snapshot")

    if run.get("split_manifest_id") != split.get("split_manifest_id"):
        errors.append("run split_manifest_id does not match supplied split")

    prereg = protocol.get("preregistration", {})
    if protocol.get("protocol_status") == "frozen":
        required_locks = (
            "primary_outcomes_locked",
            "split_locked",
            "analysis_plan_locked",
        )
        for field in required_locks:
            if prereg.get(field) is not True:
                errors.append("frozen protocol requires %s=true" % field)
        if prereg.get("test_results_accessed_before_freeze") is True:
            errors.append(
                "protocol accessed test results before freeze; confirmatory status is compromised"
            )

    records = snapshot.get("records", [])
    record_ids = [item.get("record_id") for item in records]
    if any(not _nonempty(record_id) for record_id in record_ids):
        errors.append("snapshot contains an empty record_id")
    if len(record_ids) != len(set(record_ids)):
        errors.append("snapshot contains duplicate record_id values")
    snapshot_ids = set(record_ids)

    partitions = split.get("partitions", [])
    partition_ids = [item.get("partition_id") for item in partitions]
    if len(partition_ids) != len(set(partition_ids)):
        errors.append("split contains duplicate partition_id values")

    assigned = []
    record_partition = {}
    for partition in partitions:
        partition_id = partition.get("partition_id")
        for record_id in partition.get("record_ids", []):
            assigned.append(record_id)
            if record_id in record_partition:
                errors.append("record %s is assigned to multiple partitions" % record_id)
            else:
                record_partition[record_id] = partition_id
            if record_id not in snapshot_ids:
                errors.append("split references record outside snapshot: %s" % record_id)

    if set(assigned) != snapshot_ids:
        missing = sorted(snapshot_ids - set(assigned))
        errors.append("split does not cover all snapshot records; missing=%s" % missing)

    group_keys = split.get("grouping_keys", [])
    group_values = {}
    record_by_id = {item.get("record_id"): item for item in records}
    for record_id, partition_id in record_partition.items():
        record = record_by_id.get(record_id, {})
        values = record.get("group_keys", {})
        for key in group_keys:
            value = values.get(key)
            if not _nonempty(value):
                errors.append(
                    "record %s lacks required non-empty grouping key %s"
                    % (record_id, key)
                )
                continue
            previous = group_values.get((key, value))
            if previous is not None and previous != partition_id:
                errors.append(
                    "group leakage for %s=%s across %s and %s"
                    % (key, value, previous, partition_id)
                )
            else:
                group_values[(key, value)] = partition_id

    if split.get("leakage_checks", {}).get("validation_status") != "passed":
        errors.append("split leakage_checks.validation_status must be passed")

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
        if trial.get("run_id") != run.get("run_id"):
            errors.append("Trial %s belongs to a different Run" % trial.get("trial_id"))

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
