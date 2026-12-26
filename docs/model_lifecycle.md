# Model Registry, Lifecycle, and Experiment Governance

**Status:** Proposed architecture; not an implementation claim.  
**Parent:** [System Architecture](architecture.md)

## 1. Purpose

Model governance makes model versions reproducible, comparable, scope-limited, and safely deployable. It separates the existence of a model from evidence that it is valid and permission to use it.

## 2. Distinct entities

- **Model Definition:** conceptual model family or method.
- **Model Version:** immutable architecture/configuration/weight identity.
- **Model Artifact:** weight files and supporting assets identified by content hash.
- **Experiment:** research question, hypothesis, controls, and analysis plan.
- **Training Run:** one exact training execution.
- **Evaluation Run:** one exact evaluation against pinned data, split, reference, benchmark, and protocol.
- **Validation Record:** evidence and limitations for a declared scope.
- **Release Record:** authorized decision to permit a model version for a declared use.
- **Deployment:** actual serving context, policy, and scope.

A filename such as `best.pt` is not a model identity. A version must pin artifact hashes, code revision, environment, configuration, training data snapshot, annotation/schema versions, and relevant preprocessing.

## 3. Lifecycle

Registered → Experimental → Candidate → Validated within scope → Approved → Canary → Production → Deprecated/Retired.

Rejected and rollback paths are explicit. Validation is scoped by task, view, acquisition track, recording conditions, participant population, and intended use. A model approved for 2D Side View pose is not automatically approved for Back View, Field Video, 3D reconstruction, or biomechanics.

## 4. Experiment governance

An Experiment begins with a research question and falsifiable hypothesis. It declares:
- target capability and estimand;
- candidate methods and controlled variables;
- exact Dataset Snapshot and Split Manifest(s);
- reference standard and benchmark version;
- primary/secondary outcomes and analysis plan;
- seeds, configuration, environment, and resource policy;
- failure, exclusion, missingness, and uncertainty handling.

Training Run and Evaluation Run are separate records. Evaluation must not tune the method on a protected Test partition. Any use of test results to guide development changes the status of that test set and requires a new independent evaluation set for final claims.

## 5. Model comparison

For pose estimation, compare at least:
1. each individual model;
2. best single model selected on validation data;
3. per-joint adaptive selection;
4. weighted fusion where error dependence and calibration permit;
5. oracle upper bound as a diagnostic only.

Report joint-, view-, participant-, phase-, and recording-condition results where relevant. Do not collapse performance into one score. Confidence values from different models are not directly comparable without calibration. Shared data, backbones, or assumptions can create correlated errors; fusion must not assume independence without evidence.

## 6. Training and feedback eligibility

Training eligibility, benchmark eligibility, and reference eligibility are separate. Human corrections, expert adjudications, and coach preferences have different meanings and must retain provenance. A correction does not automatically become a gold reference or training example.

Continual learning must address participant/session leakage, domain shift, class/condition coverage, catastrophic forgetting, and regression. Replay and domain-aware training are reasonable initial strategies, subject to experiment-specific evaluation.

## 7. Validation and release gates

Before approval, require:
- complete provenance and reproducibility information;
- valid dataset snapshot and split integrity;
- task-appropriate reference and benchmark;
- accuracy and condition-specific robustness evaluation;
- uncertainty and calibration assessment where applicable;
- generalization to declared unseen groups/domains;
- regression checks against approved versions;
- independent scientific review;
- explicit limitations and human release authorization.

Thresholds are task-specific and must be prespecified. Passing schema checks or unit tests does not establish scientific validity.

## 8. Deployment, canary, and rollback

A model version and its deployment are separate. One version may be used in different deployment scopes (production, canary, shadow) with distinct policies. Canary/shadow execution tests operational behaviour without silently replacing the approved model.

Rollback is deployment-scope-specific and must verify compatible preprocessing, input/output schemas, fusion policies, and downstream artifact consumers. Historical runs retain the model version they actually used.

## 9. Monitoring and model evolution

Monitor input/domain drift, prediction drift, calibration drift, and performance drift separately. Prediction-distribution changes alone do not prove degradation. Drift may trigger investigation or a proposed experiment; it does not authorize training, release, or deployment.

A Model Evolution Controller may identify recurring errors, propose hypotheses, draft experiments, and execute pre-approved low-risk runs. It cannot approve its own validation, alter protected test data, publish scientific claims, or deploy a model without authorization.

## 10. Required records

At minimum:
- model_definition, model_version, model_artifact;
- model_capability and supported_scope;
- experiment_definition and experiment_protocol;
- training_run and evaluation_run;
- evaluation_result and validation_record;
- release_record and deployment_record;
- monitoring_record, drift_assessment, and rollback_record;
- model_lineage and approval audit records.

## 11. Acceptance criteria

- Model versions are immutable and artifact hashes are checked.
- Every run pins exact code, data, split, schema, configuration, environment, and model versions.
- Validation scope is explicit and enforced at selection/serving time.
- Test data cannot silently enter training or model selection.
- Per-joint/per-view and robustness regressions are visible.
- Candidate release requires independent evaluation and human authorization.
- Canary, production, and rollback states are distinct.
- Drift cannot trigger automatic deployment.
- Historical outputs remain reproducible and traceable.
