# Research Experiment Management

The research experiment module connects the Canonical Research Record and research-assessment artifacts to reproducible experimental design and execution.

## Contracts

The companion Protocol repository defines six versioned artifacts:

- Experiment: stable research identity and question.
- Experiment Protocol: versioned hypotheses, variables, outcomes, analysis plan and preregistration state.
- Dataset Snapshot: immutable record, annotation and quality-report versions with content checksums and pseudonymous grouping keys.
- Split Manifest: exact partition assignment and leakage-check results for one Snapshot.
- Run: one execution with a fixed protocol, Snapshot, split, method, configuration and environment.
- Trial: a fold, repeat, observer trial or condition nested within one Run.

The Protocol repository is checked out at a pinned commit in CI. The pin must be updated deliberately when its contract changes.

## Executable checks

`serve_reel/code/common/research_experiments.py` provides:

- `validate_experiment_bundle(...)`: cross-artifact reference checks, exact Snapshot-to-split coverage for every fold-specific manifest, duplicate assignment checks, declared group leakage checks, frozen-protocol safeguards and Run/Trial linkage. A Run can reference multiple Split Manifests, and each Trial binds to its exact fold manifest.
- `validate_run_transition(previous_status, next_status)`: an explicit Run execution state machine.

Run status is computational only. Scientific approval is handled by the separate research-assessment and human-review processes.

## Leakage policy

The Split Manifest declares its `grouping_keys`. The Snapshot stores pseudonymous `group_keys` for each record, including participant and serve identifiers where available. The validator checks that each declared group value occurs in only one partition. Thus a participant-disjoint evaluation can group by `participant_id`; a multi-view same-serve evaluation can group by `serve_id`. These policies are declared per study rather than globally imposed.

A valid split must cover every record in the Snapshot exactly once, with no records outside the Snapshot. The validator does not infer participant identities or repair invalid splits.

## Boundaries

- JSON Schema validation is performed by the companion Protocol repository.
- Cross-artifact validation does not establish annotation correctness, reference-standard quality, model validity or causal inference.
- A frozen protocol whose test results were accessed before freeze is flagged as compromised for confirmatory interpretation; exploratory reporting may still be possible with explicit qualification.
- The module is a validation layer, not yet a persistent database registry or experiment scheduler.


## Baseline and Metric Registry integration

The companion Protocol repository defines versioned Baseline, Metric and Metric Result contracts. A Run pins its Baseline definition in `method.baseline_ref`; frozen Protocol outcomes pin exact Metric definitions in `metric_definition_ref`. Trial-specific results link the exact Run, Trial, Snapshot and Split. Cross-artifact checks are implemented in [RESEARCH_METRICS.md](RESEARCH_METRICS.md) and `serve_reel/code/common/research_metrics.py`.
