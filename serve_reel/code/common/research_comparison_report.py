"""Build a provenance-linked report from a computed Comparison and Metric."""
import math

def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _required_count(result, field):
    value = result.get(field)
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError("Comparison result %s must be a non-negative integer" % field)
    return value


def _validate_optional_number(value, field, minimum=None, maximum=None):
    if value is None:
        return
    if not _is_number(value) or not math.isfinite(value):
        raise ValueError("%s must be a finite number or null" % field)
    if minimum is not None and value < minimum:
        raise ValueError("%s is below its allowed minimum" % field)
    if maximum is not None and value > maximum:
        raise ValueError("%s is above its allowed maximum" % field)


def _directional_reading(effect, direction):
    if effect is None:
        return "not_estimable"
    if direction not in ("minimize", "maximize"):
        return "not_interpretable"
    if effect == 0:
        return "no_directional_difference"
    candidate_favored = effect < 0 if direction == "minimize" else effect > 0
    return ("metric_direction_favors_candidate" if candidate_favored
            else "metric_direction_favors_reference")


def _statistical_evidence(*, result, alpha):
    if result.get("status") != "computed":
        return "not_available"
    adjusted_p = result.get("adjusted_p_value")
    if adjusted_p is not None and alpha is not None:
        return ("adjusted_p_below_alpha" if adjusted_p < alpha
                else "adjusted_p_not_below_alpha")
    uncertainty = result.get("uncertainty", {})
    lower, upper = uncertainty.get("lower"), uncertainty.get("upper")
    if _is_number(lower) and _is_number(upper):
        return "interval_excludes_zero" if lower > 0 or upper < 0 else "interval_includes_zero"
    return "not_available"


def _normalized_effect(result, effect_definition):
    estimate = result.get("effect_estimate")
    uncertainty = dict(result.get("uncertainty", {}))
    effect_size = result.get("effect_size")
    if effect_definition == "candidate_minus_reference":
        return estimate, uncertainty, effect_size
    if effect_definition == "reference_minus_candidate":
        lower, upper = uncertainty.get("lower"), uncertainty.get("upper")
        if _is_number(lower) and _is_number(upper):
            uncertainty["lower"], uncertainty["upper"] = -upper, -lower
        if _is_number(estimate):
            estimate = -estimate
        if _is_number(effect_size):
            effect_size = -effect_size
        return estimate, uncertainty, effect_size
    raise ValueError("unsupported effect definition: %s" % effect_definition)


def build_comparison_report(*, comparison, metric, report_id, generated_at,
                            generator_repository, generator_commit,
                            limitations=None):
    """Create a report without inferring practical or scientific superiority.

    Effect estimates and confidence intervals are normalized to
    candidate-minus-reference regardless of the stored Comparison contrast.
    """
    if not isinstance(comparison, dict) or comparison.get("artifact_type") != "comparison":
        raise ValueError("comparison must be a Comparison artifact")
    if comparison.get("status") != "computed":
        raise ValueError("only a computed Comparison can be reported")
    if not isinstance(metric, dict) or metric.get("artifact_type") != "metric":
        raise ValueError("metric must be a Metric artifact")
    metric_ref = comparison.get("metric_ref", {})
    if metric_ref != {"metric_id": metric.get("metric_id"),
                      "version": metric.get("version")}:
        raise ValueError("Comparison Metric reference does not match supplied Metric")
    direction = metric.get("direction")
    if direction not in ("minimize", "maximize", "target_range", "descriptive"):
        raise ValueError("Metric direction is missing or unsupported")
    unit = metric.get("unit")
    if not isinstance(unit, str) or not unit:
        raise ValueError("Metric unit is required")
    plan = comparison.get("analysis_plan", {})
    effect_definition = plan.get("effect_definition")
    if effect_definition not in ("candidate_minus_reference", "reference_minus_candidate"):
        raise ValueError("Comparison effect definition is missing or unsupported")
    alpha = plan.get("multiple_comparison_policy", {}).get("alpha")
    if alpha is not None and (not _is_number(alpha) or not 0 < alpha < 1):
        raise ValueError("Comparison alpha must be between zero and one")

    source_results = comparison.get("results", [])
    if not isinstance(source_results, list) or not source_results:
        raise ValueError("computed Comparison must contain at least one result")
    report_results = []
    for result in source_results:
        if result.get("status") not in ("computed", "not_estimable", "invalid"):
            raise ValueError("Comparison result status is missing or unsupported")
        if not result.get("reference_arm_id") or not result.get("candidate_arm_id"):
            raise ValueError("Comparison result arm identifiers are required")
        estimate, uncertainty, effect_size = _normalized_effect(result, effect_definition)
        participant_count = result.get("participant_count")
        if not isinstance(participant_count, int) or isinstance(participant_count, bool) or participant_count < 0:
            raise ValueError("Comparison result participant_count is required")
        counts = {
            field: _required_count(result, field)
            for field in (
                "matched_sample_count", "valid_pair_count",
                "unmatched_reference_count", "unmatched_candidate_count",
                "failed_reference_count", "failed_candidate_count",
                "excluded_reference_count", "excluded_candidate_count",
                "not_evaluated_reference_count", "not_evaluated_candidate_count",
                "invalid_reference_count", "invalid_candidate_count",
            )
        }
        counts["participant_count"] = participant_count
        _validate_optional_number(estimate, "effect_estimate")
        _validate_optional_number(result.get("p_value"), "p_value", 0, 1)
        _validate_optional_number(result.get("adjusted_p_value"), "adjusted_p_value", 0, 1)
        _validate_optional_number(effect_size, "effect_size")
        _validate_optional_number(uncertainty.get("lower"), "uncertainty.lower")
        _validate_optional_number(uncertainty.get("upper"), "uncertainty.upper")
        report_results.append({
            "reference_arm_id": result.get("reference_arm_id"),
            "candidate_arm_id": result.get("candidate_arm_id"),
            "stratum": result.get("stratum", {}),
            "status": result.get("status"),
            "effect_estimate": estimate,
            "unit": unit,
            "uncertainty": uncertainty,
            "p_value": result.get("p_value"),
            "adjusted_p_value": result.get("adjusted_p_value"),
            "effect_size": effect_size,
            "counts": counts,
            "directional_reading": _directional_reading(estimate, direction),
            "statistical_evidence": _statistical_evidence(result=result, alpha=alpha),
            "practical_significance": "not_assessed",
        })

    report_limitations = list(limitations or [])
    report_limitations.extend([
        "Metric-direction reading is not, by itself, evidence of statistical or scientific superiority.",
        "Practical significance has not been assessed against a prespecified threshold.",
        "Human scientific review and release approval remain separate decisions.",
    ])
    return {
        "artifact_type": "comparison_report",
        "schema_version": "1.0.0",
        "report_id": report_id,
        "status": "generated",
        "generated_at": generated_at,
        "comparison_ref": {
            "artifact_id": comparison.get("comparison_id"),
            "version": comparison.get("schema_version"),
        },
        "metric_ref": {
            "artifact_id": metric.get("metric_id"),
            "version": metric.get("version"),
        },
        "generator": {
            "repository": generator_repository,
            "commit": generator_commit,
            "version": "0.1.0",
        },
        "metric_interpretation": {
            "direction": direction,
            "unit": unit,
            "alpha": alpha,
            "practical_significance": "not_assessed",
            "practical_significance_ref": None,
        },
        "results": report_results,
        "limitations": report_limitations,
        "scientific_approval": "not_approved",
    }
