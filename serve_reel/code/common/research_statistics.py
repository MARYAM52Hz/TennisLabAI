"""Cluster-aware statistics for paired research comparisons.

Only methods implemented here are advertised as executable. The module uses
participant clusters and never treats frames/keypoints as independent units.
"""
import json
import itertools
import math
import random


def _finite_number(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def _aggregate(values, method="mean"):
    if not values:
        raise ValueError("cannot aggregate an empty value collection")
    ordered = sorted(values)
    if method == "mean":
        return sum(ordered) / len(ordered)
    if method == "median":
        middle = len(ordered) // 2
        if len(ordered) % 2:
            return ordered[middle]
        return (ordered[middle - 1] + ordered[middle]) / 2
    raise ValueError("unsupported aggregation method: %s" % method)


def _cluster_rows(pairs):
    clusters = {}
    for index, pair in enumerate(pairs):
        if not isinstance(pair, dict):
            raise ValueError("paired observation %d must be an object" % index)
        identity = pair.get("identity", {})
        participant_id = identity.get("participant_id")
        serve_id = identity.get("serve_id")
        difference = pair.get("candidate_minus_reference")
        if participant_id is None:
            raise ValueError("participant_id is required for cluster-aware inference")
        if not _finite_number(difference):
            continue
        clusters.setdefault(participant_id, {}).setdefault(serve_id, []).append(float(difference))
    if len(clusters) < 2:
        raise ValueError("at least two independent participant clusters are required")
    return clusters


def _serve_means(cluster):
    if any(serve_id is None for serve_id in cluster):
        raise ValueError("serve_id is required for participant/serve aggregation")
    return {
        serve_id: _aggregate(values, "mean")
        for serve_id, values in cluster.items()
    }


def _participant_means(clusters):
    values = {}
    for participant_id, cluster in clusters.items():
        serves = _serve_means(cluster)
        values[participant_id] = _aggregate(list(serves.values()), "mean")
    return values


def _point_estimate(clusters, estimand):
    if estimand == "typical_participant":
        return _aggregate(list(_participant_means(clusters).values()), "mean")
    if estimand == "typical_serve":
        serve_values = []
        for cluster in clusters.values():
            serve_values.extend(_serve_means(cluster).values())
        return _aggregate(serve_values, "mean")
    if estimand == "typical_keypoint_observation":
        values = [value for cluster in clusters.values()
                  for observations in cluster.values() for value in observations]
        return _aggregate(values, "mean")
    raise ValueError("unsupported estimand: %s" % estimand)


def _quantile(values, probability):
    ordered = sorted(values)
    if not ordered:
        raise ValueError("bootstrap distribution is empty")
    position = probability * (len(ordered) - 1)
    lower = int(math.floor(position))
    upper = int(math.ceil(position))
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def cluster_bootstrap_paired_difference(pairs, *, estimand="typical_participant",
                                        confidence_level=0.95, n_resamples=2000,
                                        seed=0):
    """Participant-cluster bootstrap CI for candidate-minus-reference differences."""
    if not (0 < confidence_level < 1):
        raise ValueError("confidence_level must be between zero and one")
    if not isinstance(n_resamples, int) or n_resamples < 100:
        raise ValueError("n_resamples must be an integer >= 100")
    clusters = _cluster_rows(pairs)
    participant_ids = sorted(clusters, key=lambda value: str(value))
    estimate = _point_estimate(clusters, estimand)
    rng = random.Random(seed)
    distribution = []

    for _ in range(n_resamples):
        sampled_ids = [rng.choice(participant_ids) for _ in participant_ids]
        if estimand == "typical_participant":
            participant_values = []
            for participant_id in sampled_ids:
                serves = list(_serve_means(clusters[participant_id]).values())
                sampled_serves = [rng.choice(serves) for _ in serves]
                participant_values.append(_aggregate(sampled_serves, "mean"))
            statistic = _aggregate(participant_values, "mean")
        elif estimand == "typical_serve":
            sampled_serves_all = []
            for participant_id in sampled_ids:
                serves = list(_serve_means(clusters[participant_id]).values())
                sampled_serves_all.extend(rng.choice(serves) for _ in serves)
            statistic = _aggregate(sampled_serves_all, "mean")
        elif estimand == "typical_keypoint_observation":
            sampled_values = []
            for participant_id in sampled_ids:
                sampled_values.extend(
                    value for observations in clusters[participant_id].values()
                    for value in observations
                )
            statistic = _aggregate(sampled_values, "mean")
        else:
            raise ValueError("unsupported estimand: %s" % estimand)
        distribution.append(statistic)

    tail = (1 - confidence_level) / 2
    return {
        "estimate": estimate,
        "lower": _quantile(distribution, tail),
        "upper": _quantile(distribution, 1 - tail),
        "confidence_level": confidence_level,
        "method": "cluster_bootstrap",
        "resampling_unit": "participant",
        "n_participants": len(participant_ids),
        "n_serves": sum(len(cluster) for cluster in clusters.values()),
        "n_valid_pairs": sum(
            len(values) for cluster in clusters.values() for values in cluster.values()
        ),
        "n_resamples": n_resamples,
        "seed": seed,
    }


def paired_cluster_sign_flip_test(pairs, *, estimand="typical_participant",
                                  alternative="two_sided", seed=0,
                                  monte_carlo_samples=20000):
    """Participant-cluster sign-flip permutation test for paired differences."""
    if alternative not in ("two_sided", "greater", "less"):
        raise ValueError("unsupported alternative")
    clusters = _cluster_rows(pairs)
    participant_ids = sorted(clusters, key=lambda value: str(value))
    if estimand == "typical_participant":
        contributions = [
            _participant_means(clusters)[participant_id]
            for participant_id in participant_ids
        ]
        denominator = len(contributions)
    elif estimand == "typical_serve":
        contributions = [
            sum(_serve_means(clusters[participant_id]).values())
            for participant_id in participant_ids
        ]
        denominator = sum(len(_serve_means(clusters[p]).values()) for p in participant_ids)
    elif estimand == "typical_keypoint_observation":
        contributions = [
            sum(value for observations in clusters[participant_id].values()
                for value in observations)
            for participant_id in participant_ids
        ]
        denominator = sum(
            len(values) for cluster in clusters.values() for values in cluster.values()
        )
    else:
        raise ValueError("unsupported estimand: %s" % estimand)

    observed = sum(contributions) / denominator
    n = len(contributions)
    exact = n <= 16
    if exact:
        sign_vectors = itertools.product((-1, 1), repeat=n)
        statistics = [sum(sign * value for sign, value in zip(signs, contributions))
                      / denominator for signs in sign_vectors]
        total = len(statistics)
        if alternative == "two_sided":
            extreme = sum(abs(value) >= abs(observed) - 1e-12 for value in statistics)
        elif alternative == "greater":
            extreme = sum(value >= observed - 1e-12 for value in statistics)
        else:
            extreme = sum(value <= observed + 1e-12 for value in statistics)
        p_value = extreme / total
        method = "exact_participant_sign_flip"
    else:
        rng = random.Random(seed)
        extreme = 0
        total = monte_carlo_samples
        for _ in range(total):
            statistic = sum(rng.choice((-1, 1)) * value for value in contributions) / denominator
            if alternative == "two_sided":
                is_extreme = abs(statistic) >= abs(observed) - 1e-12
            elif alternative == "greater":
                is_extreme = statistic >= observed - 1e-12
            else:
                is_extreme = statistic <= observed + 1e-12
            extreme += int(is_extreme)
        p_value = (extreme + 1) / (total + 1)
        method = "monte_carlo_participant_sign_flip"
    return {
        "estimate": observed,
        "p_value": p_value,
        "method": method,
        "resampling_unit": "participant",
        "n_participants": n,
        "permutations": total,
        "seed": seed,
        "alternative": alternative,
    }


def standardized_paired_effect_size(pairs):
    """Cohen's dz from participant-level mean paired differences."""
    clusters = _cluster_rows(pairs)
    values = list(_participant_means(clusters).values())
    mean_value = _aggregate(values, "mean")
    if len(values) < 2:
        return None
    variance = sum((value - mean_value) ** 2 for value in values) / (len(values) - 1)
    standard_deviation = math.sqrt(variance)
    if standard_deviation == 0:
        return None
    return mean_value / standard_deviation


def adjust_p_values(p_values, method="holm"):
    """Return adjusted p-values in original order; None values remain None."""
    if method not in ("none", "holm", "benjamini_hochberg"):
        raise ValueError("unsupported p-value correction: %s" % method)
    indexed = [(index, value) for index, value in enumerate(p_values) if value is not None]
    for _, value in indexed:
        if not _finite_number(value) or value < 0 or value > 1:
            raise ValueError("p-values must be finite numbers in [0, 1]")
    adjusted = [None] * len(p_values)
    if method == "none":
        for index, value in indexed:
            adjusted[index] = value
        return adjusted
    ordered = sorted(indexed, key=lambda item: item[1])
    m = len(ordered)
    if method == "holm":
        running_max = 0.0
        for rank, (index, value) in enumerate(ordered):
            candidate = min(1.0, (m - rank) * value)
            running_max = max(running_max, candidate)
            adjusted[index] = running_max
    else:
        running_min = 1.0
        for reverse_rank in range(m - 1, -1, -1):
            index, value = ordered[reverse_rank]
            rank = reverse_rank + 1
            candidate = min(1.0, value * m / rank)
            running_min = min(running_min, candidate)
            adjusted[index] = running_min
    return adjusted


def _comparison_result_for_pairs(*, paired, pairs, stratum, plan, method,
                                  estimand, n_resamples, seed, minimum_clusters):
    valid_pairs = [pair for pair in pairs
                   if _finite_number(pair.get("candidate_minus_reference"))]
    counts = {
        "matched_sample_count": len(pairs),
        "unmatched_reference_count": 0,
        "unmatched_candidate_count": 0,
        "failed_reference_count": sum(
            pair.get("reference_status") == "inference_failed" for pair in pairs
        ),
        "failed_candidate_count": sum(
            pair.get("candidate_status") == "inference_failed" for pair in pairs
        ),
        "excluded_reference_count": sum(
            pair.get("reference_status") == "excluded" for pair in pairs
        ),
        "excluded_candidate_count": sum(
            pair.get("candidate_status") == "excluded" for pair in pairs
        ),
        "not_evaluated_reference_count": sum(
            pair.get("reference_status") == "not_evaluated" for pair in pairs
        ),
        "not_evaluated_candidate_count": sum(
            pair.get("candidate_status") == "not_evaluated" for pair in pairs
        ),
        "invalid_reference_count": sum(
            pair.get("reference_status") == "invalid" for pair in pairs
        ),
        "invalid_candidate_count": sum(
            pair.get("candidate_status") == "invalid" for pair in pairs
        ),
        "valid_pair_count": len(valid_pairs),
    }
    result = {
        "reference_arm_id": paired.get("reference_arm_id"),
        "candidate_arm_id": paired.get("candidate_arm_id"),
        "stratum": stratum,
        **counts,
        "effect_estimate": None,
        "uncertainty": {"method": "none", "confidence_level": None,
                        "lower": None, "upper": None},
        "p_value": None,
        "adjusted_p_value": None,
        "effect_size": None,
        "status": "not_estimable",
    }
    participant_ids = {
        pair.get("identity", {}).get("participant_id")
        for pair in valid_pairs
        if pair.get("identity", {}).get("participant_id") is not None
    }
    result["participant_count"] = len(participant_ids)
    if len(participant_ids) < minimum_clusters or not valid_pairs:
        return result

    sign = -1 if plan.get("effect_definition") == "reference_minus_candidate" else 1
    if sign == -1:
        valid_pairs = [
            dict(pair, candidate_minus_reference=-pair["candidate_minus_reference"])
            for pair in valid_pairs
        ]
    if method == "cluster_bootstrap":
        estimate = cluster_bootstrap_paired_difference(
            valid_pairs, estimand=estimand,
            confidence_level=plan.get("confidence_level", 0.95),
            n_resamples=n_resamples, seed=seed,
        )
        result["uncertainty"] = {
            "method": "cluster_bootstrap",
            "confidence_level": estimate["confidence_level"],
            "lower": estimate["lower"], "upper": estimate["upper"],
        }
        result["effect_estimate"] = estimate["estimate"]
    elif method == "paired_permutation":
        estimate = paired_cluster_sign_flip_test(
            valid_pairs, estimand=estimand, seed=seed,
        )
        result["p_value"] = estimate["p_value"]
        result["effect_estimate"] = estimate["estimate"]
    else:
        result["effect_estimate"] = _point_estimate(_cluster_rows(valid_pairs), estimand)
    result["effect_size"] = standardized_paired_effect_size(valid_pairs)
    result["status"] = "computed"
    return result


def compute_comparison_statistics(*, comparison, pairing_result, n_resamples=2000,
                                  seed=0):
    """Compute overall and prespecified one-dimensional stratified comparisons.

    Each declared dimension is analyzed independently. The engine does not create
    Cartesian interactions. Missing labels form an explicit null stratum.
    """
    if pairing_result.get("status") == "invalid":
        return {"status": "invalid", "errors": pairing_result.get("errors", []),
                "results": []}
    plan = comparison.get("analysis_plan", {})
    estimand = plan.get("estimand")
    method = plan.get("statistical_method")
    if plan.get("resampling_unit") != "participant":
        return {"status": "invalid",
                "errors": ["current statistical engine requires participant resampling"],
                "results": []}
    if method not in ("cluster_bootstrap", "paired_permutation", "descriptive_only"):
        return {"status": "invalid",
                "errors": ["statistical method is not implemented: %s" % method],
                "results": []}
    estimand = plan.get("estimand")
    aggregation_unit = plan.get("aggregation_unit")
    expected_aggregation = {
        "typical_participant": "participant",
        "typical_serve": "serve",
        "typical_keypoint_observation": "keypoint_observation",
    }.get(estimand)
    if expected_aggregation is None:
        return {"status": "invalid",
                "errors": ["estimand is not implemented: %s" % estimand],
                "results": []}
    if aggregation_unit != expected_aggregation:
        return {"status": "invalid",
                "errors": ["aggregation_unit %s is incompatible with estimand %s; expected %s"
                           % (aggregation_unit, estimand, expected_aggregation)],
                "results": []}
    effect_definition = plan.get("effect_definition")
    if effect_definition not in ("candidate_minus_reference", "reference_minus_candidate"):
        return {"status": "invalid",
                "errors": ["effect definition is not implemented: %s" % effect_definition],
                "results": []}

    stratification = comparison.get("stratification", {})
    dimensions = stratification.get("dimensions", [])
    minimum_clusters = max(2, stratification.get("minimum_cluster_count") or 2)
    results = []
    errors = []

    for paired in pairing_result.get("comparisons", []):
        if paired.get("status") != "paired":
            results.append({
                "reference_arm_id": paired.get("reference_arm_id"),
                "candidate_arm_id": paired.get("candidate_arm_id"),
                "stratum": {},
                **paired.get("counts", {}),
                "participant_count": 0,
                "effect_estimate": None,
                "uncertainty": {"method": "none", "confidence_level": None,
                                "lower": None, "upper": None},
                "p_value": None, "adjusted_p_value": None, "effect_size": None,
                "status": "not_estimable",
            })
            continue

        all_pairs = paired.get("pairs", [])
        try:
            overall = _comparison_result_for_pairs(
                paired=paired, pairs=all_pairs, stratum={}, plan=plan,
                method=method, estimand=estimand, n_resamples=n_resamples,
                seed=seed, minimum_clusters=2,
            )
            results.append(overall)
            for dimension_index, dimension in enumerate(dimensions):
                groups = {}
                for pair in all_pairs:
                    metadata = pair.get("stratification", {})
                    value = metadata.get(dimension)
                    group_key = json.dumps(value, sort_keys=True, ensure_ascii=False)
                    groups.setdefault(group_key, (value, []))[1].append(pair)
                for group_index, group_key in enumerate(sorted(groups)):
                    value, group_pairs = groups[group_key]
                    result = _comparison_result_for_pairs(
                        paired=paired, pairs=group_pairs,
                        stratum={dimension: value}, plan=plan, method=method,
                        estimand=estimand, n_resamples=n_resamples,
                        seed=seed + 1 + dimension_index * 10000 + group_index,
                        minimum_clusters=minimum_clusters,
                    )
                    results.append(result)
        except (ValueError, KeyError) as exc:
            errors.append("candidate %s: %s" % (paired.get("candidate_arm_id"), exc))

    correction = plan.get("multiple_comparison_policy", {}).get("method", "none")
    p_values = [result["p_value"] for result in results]
    if any(value is not None for value in p_values):
        try:
            adjusted = adjust_p_values(p_values, correction)
            for result, value in zip(results, adjusted):
                result["adjusted_p_value"] = value
        except ValueError as exc:
            errors.append(str(exc))
    return {"status": "invalid" if errors else "computed",
            "errors": errors, "results": results}
