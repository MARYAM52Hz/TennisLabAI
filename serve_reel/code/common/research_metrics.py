"""Cross-artifact validation for registered baselines, metrics and results.

These checks validate provenance and scientific preconditions. They do not
compute metrics, certify reference data, or grant scientific approval.
"""
import math


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def _add(errors, condition, message):
    if not condition:
        errors.append(message)


def validate_metric_result_bundle(*, baseline, metric, experiment, protocol,
                                  snapshot, split_manifest, run, trial, result):
    """Return consistency errors for one Metric Result and its exact context.

    Each supplied artifact should first pass its own JSON Schema validator.
    The function intentionally validates one Trial-specific result at a time.
    """
    errors = []
    expected_types = (
        ("baseline", baseline, "baseline"),
        ("metric", metric, "metric"),
        ("experiment", experiment, "experiment"),
        ("protocol", protocol, "experiment_protocol"),
        ("snapshot", snapshot, "dataset_snapshot"),
        ("split_manifest", split_manifest, "split_manifest"),
        ("run", run, "run"),
        ("trial", trial, "trial"),
        ("result", result, "metric_result"),
    )
    for name, artifact, expected_type in expected_types:
        if not isinstance(artifact, dict):
            errors.append("%s must be an object" % name)
        elif artifact.get("artifact_type") != expected_type:
            errors.append("%s.artifact_type must be %s" % (name, expected_type))
    if errors:
        return errors

    metric_ref = result.get("metric_ref", {})
    baseline_ref = result.get("baseline_ref", {})
    _add(errors, metric_ref.get("metric_id") == metric.get("metric_id"),
         "Metric Result references a different Metric")
    _add(errors, metric_ref.get("version") == metric.get("version"),
         "Metric Result metric version does not match supplied Metric")
    _add(errors, baseline_ref.get("baseline_id") == baseline.get("baseline_id"),
         "Metric Result references a different Baseline")
    _add(errors, baseline_ref.get("version") == baseline.get("version"),
         "Metric Result baseline version does not match supplied Baseline")

    _add(errors, protocol.get("experiment_id") == experiment.get("experiment_id"),
         "Protocol belongs to a different Experiment")
    _add(errors, run.get("experiment_id") == experiment.get("experiment_id"),
         "Run belongs to a different Experiment")
    _add(errors, result.get("experiment_id") == experiment.get("experiment_id"),
         "Metric Result belongs to a different Experiment")
    _add(errors, run.get("protocol_version") == protocol.get("protocol_version"),
         "Run protocol_version does not match supplied Protocol")
    _add(errors, run.get("dataset_snapshot_id") == snapshot.get("dataset_snapshot_id"),
         "Run references a different Dataset Snapshot")
    _add(errors, result.get("dataset_snapshot_id") == snapshot.get("dataset_snapshot_id"),
         "Metric Result references a different Dataset Snapshot")

    _add(errors, trial.get("run_id") == run.get("run_id"),
         "Trial belongs to a different Run")
    _add(errors, result.get("run_id") == run.get("run_id"),
         "Metric Result belongs to a different Run")
    _add(errors, result.get("trial_id") == trial.get("trial_id"),
         "Metric Result references a different Trial")
    _add(errors, trial.get("trial_id") in run.get("trial_ids", []),
         "Trial is not registered in the Run trial_ids")
    _add(errors, result.get("split_manifest_id") == trial.get("split_manifest_id"),
         "Metric Result Split Manifest does not match its Trial")
    _add(errors, result.get("split_manifest_id") in run.get("split_manifest_ids", []),
         "Metric Result Split Manifest is not registered in the Run")
    _add(errors, split_manifest.get("split_manifest_id") == trial.get("split_manifest_id"),
         "Trial references a different supplied Split Manifest")
    _add(errors, split_manifest.get("dataset_snapshot_id") == snapshot.get("dataset_snapshot_id"),
         "Split Manifest belongs to a different Dataset Snapshot")
    _add(errors, split_manifest.get("leakage_checks", {}).get("validation_status") == "passed",
         "Split Manifest leakage checks must be passed")

    partition_id = trial.get("partition_id")
    if partition_id is not None:
        partition_ids = [p.get("partition_id") for p in split_manifest.get("partitions", [])]
        _add(errors, partition_id in partition_ids,
             "Trial partition_id is absent from its Split Manifest")
    if split_manifest.get("split_strategy") == "cross_validation":
        _add(errors, trial.get("fold_id") == split_manifest.get("fold_id"),
             "Trial fold_id does not match its Split Manifest")

    run_baseline_ref = run.get("method", {}).get("baseline_ref")
    _add(errors, isinstance(run_baseline_ref, dict),
         "Run method must pin a versioned baseline_ref")
    if isinstance(run_baseline_ref, dict):
        _add(errors, run_baseline_ref.get("artifact_type") == "baseline",
             "Run method baseline_ref must have artifact_type=baseline")
        _add(errors, run_baseline_ref.get("artifact_id") == baseline.get("baseline_id"),
             "Run baseline_ref does not match supplied Baseline")
        _add(errors, run_baseline_ref.get("version") == baseline.get("version"),
             "Run baseline_ref version does not match supplied Baseline")

    # A frozen protocol must pin the exact Metric version for every declared outcome.
    outcomes = protocol.get("outcomes", {})
    declared = []
    for role in ("primary", "secondary", "exploratory"):
        declared.extend(outcomes.get(role, []))
    matching = [o for o in declared if o.get("metric_id") == metric.get("metric_id")]
    _add(errors, bool(matching),
         "Metric is not declared as an outcome in the Experiment Protocol")
    if protocol.get("protocol_status") == "frozen":
        _add(errors, all(
            isinstance(o.get("metric_definition_ref"), dict)
            and o["metric_definition_ref"].get("artifact_type") == "metric"
            and o["metric_definition_ref"].get("artifact_id") == metric.get("metric_id")
            and o["metric_definition_ref"].get("version") == metric.get("version")
            for o in matching
        ), "Frozen Protocol must pin the exact Metric definition version")

    # Check applicability against the Trial's recorded condition when constrained.
    applicability = baseline.get("applicability", {})
    condition = trial.get("condition", {})
    for baseline_key, trial_key in (
        ("views", "view"),
        ("camera_statuses", "camera_status"),
        ("acquisition_tracks", "acquisition_track"),
    ):
        allowed = applicability.get(baseline_key, [])
        observed = condition.get(trial_key)
        if allowed and observed is not None:
            _add(errors, observed in allowed,
                 "Baseline is not applicable to Trial %s=%s" % (trial_key, observed))

    _add(errors, result.get("reference", {}).get("type") in
         metric.get("reference_standard", {}).get("accepted_types", []),
         "Metric Result reference type is not accepted by the Metric")
    if metric.get("reference_standard", {}).get("required") is True:
        _add(errors, result.get("reference", {}).get("type") != "none",
             "Metric requires a reference standard")
        _add(errors, _nonempty(result.get("reference", {}).get("version")),
             "Required reference standard must have a version")

    metric_unit = metric.get("unit")
    result_data = result.get("result", {})
    _add(errors, result_data.get("unit") == metric_unit,
         "Metric Result unit does not match Metric unit")
    aggregation = result_data.get("aggregation")
    supported = metric.get("aggregation", {}).get("supported_methods", [])
    default_aggregation = metric.get("aggregation", {}).get("default_method")
    _add(errors, aggregation == default_aggregation or aggregation in supported,
         "Metric Result aggregation is not supported by the Metric")

    sample_count = result.get("evaluated_sample_set", {}).get("sample_count")
    valid_count = result_data.get("valid_count")
    excluded_count = result_data.get("excluded_count")
    not_evaluated_count = result_data.get("not_evaluated_count")
    if all(isinstance(v, int) and not isinstance(v, bool) for v in
           (sample_count, valid_count, excluded_count, not_evaluated_count)):
        _add(errors, valid_count + excluded_count + not_evaluated_count == sample_count,
             "Metric Result sample accounting does not equal sample_count")
    else:
        errors.append("Metric Result sample accounting fields must be integers")

    status = result.get("status")
    value = result_data.get("value")
    if status == "computed":
        _add(errors, isinstance(value, (int, float)) and not isinstance(value, bool)
             and math.isfinite(value),
             "Computed Metric Result requires a finite numeric value")
        _add(errors, valid_count > 0,
             "Computed Metric Result requires at least one valid observation")
        _add(errors, run.get("status") == "completed",
             "Computed Metric Result requires a completed Run")
        _add(errors, trial.get("status") == "completed",
             "Computed Metric Result requires a completed Trial")
        computation = result.get("computation", {})
        environment = run.get("environment", {})
        _add(errors, computation.get("code_repository") == environment.get("code_repository"),
             "Metric Result code repository does not match Run environment")
        _add(errors, computation.get("code_commit") == environment.get("code_commit"),
             "Metric Result code commit does not match Run environment")
    else:
        _add(errors, value is None,
             "Not-assessed or invalid Metric Result must not publish a numeric value")
        if status == "not_assessed":
            _add(errors, valid_count == 0 and excluded_count == 0
                 and not_evaluated_count == sample_count,
                 "Not-assessed result must account for all samples as not evaluated")

    uncertainty = result.get("uncertainty", {})
    policy = metric.get("uncertainty_policy", {})
    if status == "computed" and policy.get("reporting_required") is True:
        _add(errors, uncertainty.get("method") != "none",
             "Metric requires uncertainty reporting for computed results")
        policy_method = policy.get("method")
        if policy_method not in (None, "none", "custom"):
            _add(errors, uncertainty.get("method") == policy_method,
                 "Metric Result uncertainty method does not match Metric policy")
        policy_level = policy.get("confidence_level")
        if policy_level is not None:
            _add(errors, uncertainty.get("confidence_level") == policy_level,
                 "Metric Result confidence level does not match Metric policy")
    if uncertainty.get("method") in ("confidence_interval", "bootstrap"):
        lower, upper = uncertainty.get("lower"), uncertainty.get("upper")
        finite_bounds = (
            isinstance(lower, (int, float)) and not isinstance(lower, bool)
            and math.isfinite(lower) and isinstance(upper, (int, float))
            and not isinstance(upper, bool) and math.isfinite(upper)
        )
        _add(errors, finite_bounds,
             "Confidence interval requires finite numeric lower and upper bounds")
        if finite_bounds:
            _add(errors, lower <= upper, "Confidence interval lower bound exceeds upper bound")
        _add(errors, uncertainty.get("confidence_level") is not None,
             "Confidence interval requires a confidence_level")
    return errors
