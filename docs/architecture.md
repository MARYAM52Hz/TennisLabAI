# TennisLabAI System Architecture

**Document type:** Research-framework architecture and target-system blueprint  
**Status:** Architecture baseline; conceptual modules are not claims of implementation  
**Scope:** Tennis serve as the initial research task, with an extensible path toward broader tennis movement analysis  
**Companion document:** [Project Roadmap](roadmap.md)

## 1. Project identity

TennisLabAI is a research framework for evidence-grounded tennis movement understanding and performance intelligence. It is not a single pose-estimation model, a single video-processing script, or an assumption that every athlete must use laboratory equipment.

The long-term system has two connected objectives:

1. **Tennis Video Understanding:** identify and represent what is observable in tennis video, including players, court geometry, body pose, hands, racket, ball, temporal phases, and events.
2. **Tennis Performance Intelligence:** interpret validated observations in biomechanical and task context, characterize an athlete's own movement and performance, identify potentially meaningful technique issues, and support evidence-based coaching decisions.

The second objective depends on the first, but neither a detected anomaly nor a statistical difference is automatically a technical error. A coaching recommendation requires additional evidence and human interpretation.

## 2. Scope and acquisition strategy

### 2.1 Initial task scope

The initial research scope is the **tennis serve**, using both **side and back views** and preserving whether the camera is fixed or moving. These are acquisition descriptors, not a claim that every view or camera condition is already supported by every executable module.

The system must preserve the distinction between the broad research dataset and the narrower assumptions of any current analysis tool.

### 2.2 Two acquisition tracks

| Track | Intended evidence | Architectural policy |
|---|---|---|
| Field Acquisition | Player-submitted consumer-phone video; variable camera, lighting, frame rate, resolution, compression, blur, and camera motion | Must not require expensive cameras, multiple views, or wearable sensors. Preserve acquisition limitations and support task-specific quality assessment and abstention. |
| Controlled Laboratory Acquisition | Team-recorded video and, where available, synchronized reference instruments such as IMUs or motion capture | Use explicit calibration, clock-domain, synchronization, coordinate-frame, instrument, and uncertainty records. A sensor is not assumed to be available merely because the architecture supports it. |

Both tracks use shared canonical data and quantity contracts while retaining separate provenance, acquisition protocols, and validity domains.

RGB video is the minimum intended field input. IMU is an optional laboratory modality, not a universal ground truth. EMG, force plates, high-speed cameras, and instrumented rackets remain optional future integrations whose availability must be established independently.

## 3. System boundaries: framework versus executable applications

TennisLabAI has a broad research-framework target and may contain smaller executable applications.

- **Research Framework:** the long-term architecture, scientific contracts, data governance, evaluation, and connected research modules.
- **Serve Reel:** a bounded executable application for preparing and analysing a tennis-serve video using its supported input and calibration assumptions.
- **Annotation Protocol:** the companion source of annotation definitions and canonical data contracts. Its schemas and versions must be pinned when consumed.
- **Future Research Modules:** planned capabilities such as general field-video understanding, multimodal estimation, OpenSim integration, performance intelligence, and continual learning.

A feature described in this architecture or roadmap is a design target until code, tests, validation evidence, and an implementation status establish otherwise. The existence of a schema or validator does not imply that the corresponding end-to-end scientific capability is implemented.

## 4. Architectural principles

1. **Evidence before inference.** Preserve original observations and distinguish them from estimates, derived quantities, model-implied values, interpolation, predictions, and human corrections.
2. **Raw data is immutable.** Preprocessing creates versioned derived artifacts; it never silently replaces the original recording.
3. **Uncertainty is first-class.** Missing, unknown, uncalibrated, non-identifiable, and low-confidence states must remain explicit. Unknown uncertainty is never treated as zero.
4. **Task- and quantity-specific validity.** A trial can be suitable for 2D ball tracking but unsuitable for 3D biomechanics. A poor wrist estimate does not invalidate every joint.
5. **Modality-aware design.** Field video must remain useful without laboratory sensors. Multimodal fusion is conditional on valid synchronization, calibration, coordinate compatibility, and incremental evidence.
6. **Independent validation.** A model cannot validate itself merely by agreeing with another model that shares its data, assumptions, or failure modes.
7. **Human scientific oversight.** Automated outputs remain reviewable, traceable, and reversible. No model or agent can grant scientific approval or deploy a model autonomously.
8. **Reproducibility by construction.** Pin data, annotation, schema, split, model, code, preprocessing, calibration, configuration, and policy versions.
9. **Modular evolution.** Start with a maintainable modular monolith and stable interfaces; introduce distributed services only when measured requirements justify them.
10. **No unsupported clinical claims.** Performance analysis is not medical diagnosis, injury prediction, or clinical assessment without a separately designed and validated scope.

## 5. High-level architecture

The system is organized into connected planes. These are logical responsibilities, not a requirement to deploy separate microservices.

~~~text
                  HUMAN SCIENTIFIC SUPERVISOR
             Coach / Expert Review / Athlete Context
                              |
                              v
+-------------------------------------------------------------+
| Governance, Review, Evidence, Policy and Autonomy Control   |
+-------------------------------------------------------------+
                              |
                              v
+-------------------------------------------------------------+
| Performance Intelligence and Research Interpretation       |
| Baselines | Technique Hypotheses | Longitudinal Change       |
| Learning | Coaching Support | Research Questions             |
+-------------------------------------------------------------+
                              |
                              v
+-------------------------------------------------------------+
| Scientific Estimation and Validation                       |
| Quantity Registry | Physics | Biomechanics | Identifiability|
| Reference Data | Metrology | Benchmarks | Reproducibility    |
+-------------------------------------------------------------+
                              |
                              v
+-------------------------------------------------------------+
| Perception and Temporal Understanding                      |
| Player | Pose | Hands | Racket | Ball | Court | Events       |
| Multi-model Estimation | Tracking | Uncertainty              |
+-------------------------------------------------------------+
                              |
                              v
+-------------------------------------------------------------+
| Acquisition and Evidence Preparation                       |
| Field Video | Laboratory Streams | QC | Preprocessing       |
| Annotation | Dataset Governance | Synchronization           |
+-------------------------------------------------------------+
                              |
                              v
+-------------------------------------------------------------+
| Data and Execution Foundation                              |
| Immutable Artifact Store | Metadata | Schemas | Runs        |
| Workflow | Provenance | Logs | Access and Retention          |
+-------------------------------------------------------------+
~~~

Every layer consumes versioned artifacts and emits artifacts with provenance, status, limitations, and explicit dependencies. The diagram does not imply that every layer is currently executable.

## 6. Core capability groups

### 6.1 Acquisition, provenance, and trial context

Responsibilities:

- Represent participants using privacy-preserving identifiers and maintain Session, Experiment, Trial, Stream, and acquisition-track relationships.
- Preserve source video, original metadata, hashes, timestamps, frame count, nominal and actual frame timing, and camera status.
- Keep Field and Laboratory provenance distinct.
- Record consent, permitted use, access policy, retention, and dataset eligibility.
- Preserve the original source even when decoding, transcoding, or preprocessing creates derived files.

A trial may contain multiple streams, but a multi-view or multi-sensor trial must not be assumed synchronized merely because files share a trial identifier.

### 6.2 Data quality and uncertainty-aware preprocessing

Quality is assessed at multiple levels:

- Video integrity and container/codec metadata.
- Frame-level blur, exposure, noise, compression, sharpness, and missing/duplicated frames.
- Temporal-window camera motion, frame drops, timestamp regularity, and motion-blur variation.
- Region-level player, joint, ball, racket, and court-line visibility.
- Task-specific suitability for pose, ball, racket, court, event, or biomechanical estimation.

Preprocessing is task-aware. Denoising, contrast enhancement, sharpening, stabilization, resizing, super-resolution, and frame interpolation can change evidence. Each operation therefore requires versioned parameters, coordinate/time transforms where relevant, impact assessment, and validation against original evidence. Generative enhancement must never be treated as direct observation or a reference standard.

The system retains original and processed views together. Synthetic or interpolated content is explicitly marked.

### 6.3 Annotation, review, and label governance

The annotation workflow is model-assisted but human-governed:

1. Generate candidate labels with suitable models or tools.
2. Present source evidence, temporal context, and model uncertainty.
3. Allow human correction and adjudication.
4. Preserve source labels, proposed labels, corrections, and adjudicated labels as distinct versions.
5. Record annotator identity under appropriate privacy controls, task scope, rationale, and review history.
6. Assess annotation quality and reference eligibility before a dataset is used as a benchmark or training source.

The initial annotation domain includes court geometry and lines, player, body keypoints, hands, racket components, ball, and temporally grounded events and serve phases. The companion Annotation Protocol remains the authoritative source for the exact label taxonomy and schema version.

Model-generated labels are never marked human-verified by default. Human agreement is evidence about annotation reliability, not proof of absolute physical truth.

### 6.4 Perception, tracking, and temporal understanding

Perception is a collection of task-specific capabilities rather than one monolithic model:

- Player detection and identity/track continuity.
- Multi-model 2D pose estimation, including per-joint selection or fusion when validated.
- Hand and wrist estimation with visibility and occlusion state.
- Racket detection, component/face/handle representation, and tracking.
- Ball detection, localization, and trajectory tracking.
- Court, line, intersection, and net understanding.
- Serve phases and event detection, including racket-ball and ball-ground events.

Temporal reasoning must preserve native timestamps, variable frame rate, dropped frames, and the temporal resolution limits of the source. Event times may be directly observed, bracketed within an interval, estimated by a model, or unresolved. Synthetic frames cannot silently increase the claimed temporal precision.

### 6.5 Calibration, measurement science, and coordinate systems

Calibration and metrology are shared scientific infrastructure, not optional post-processing details.

The system must distinguish image pixels, normalized image coordinates, camera coordinates, world/lab coordinates, court coordinates, body-local coordinates, anatomical coordinates, and sensor-local coordinates. Each transform records direction, units, axes, conventions, calibration source, version, validity interval, and uncertainty.

Camera calibration distinguishes planar homography from full 3D calibration. A court homography does not, by itself, recover arbitrary 3D body motion. IMU processing requires sensor identity, placement, sensor-to-segment calibration, sampling, clock domain, orientation convention, drift assessment, and synchronization evidence.

Measurement records distinguish accuracy, precision, resolution, repeatability, reproducibility, bias, drift, and uncertainty. Longitudinal change must be compared with measurement error and the athlete's natural variability.

### 6.6 Multimodal synchronization and fusion

Fusion is conditional, quantity-specific, and uncertainty-aware.

- Preserve each modality's native timestamps and clock domain.
- Estimate offset and drift; a constant offset is insufficient when clocks drift.
- Validate temporal alignment and coordinate transforms before fusion.
- Prefer late fusion as the initial strategy; intermediate and early fusion require task-specific evidence.
- Compare each modality's incremental value through ablation and missing-modality tests.
- Preserve disagreement and competing hypotheses when sources conflict.
- Support single-source selection, weighted fusion, feature fusion, constraint-guided fusion, temporal fusion, conflict preservation, and abstention.

Agreement between modalities is not automatically independent validation. Shared data, calibration, or model assumptions must be recorded because errors may be correlated.

### 6.7 Quantity registry, physics, and biomechanics

A canonical Quantity Registry defines each target quantity, units, coordinate frame, temporal support, valid domain, dependencies, and allowed epistemic status.

The architecture separates:

- Quantity definition.
- Raw or reference observation.
- Model estimate.
- Derived quantity.
- Model-implied quantity.
- Human-corrected quantity.
- Metric definition and metric result.

Physics- and biomechanics-informed estimators act as constraints, priors, and consistency checks; they do not overwrite visual evidence or manufacture observations. Relevant engines may include court geometry, ball dynamics, racket impact, human biomechanics, and physical-consistency assessment.

OpenSim is a possible biomechanical analysis backend, not an end-to-end video model. Inverse kinematics, inverse dynamics, static optimization, joint moments, and muscle-force estimates each have different input and reference requirements. For example, inverse dynamics generally requires external-force information; kinematics alone does not establish measured joint moments or muscle forces.

The system must assess observability and identifiability separately. A numerically stable estimate is not necessarily uniquely identifiable physiologically. Valid outcomes include identifiable, partially identifiable, non-identifiable, and insufficient data.

### 6.8 Reference data, metrology, benchmarks, and reproducibility

A reference is quantity- and purpose-specific. Raw instrument measurements, expert-adjudicated annotations, human labels, instrument-derived estimates, and model outputs are different evidence classes. No source is an absolute ground truth for every quantity.

Each reference definition records method, instrument, calibration, coordinate frame, temporal/spatial resolution, uncertainty, known errors, validity domain, and approval status. Eligibility is assessed per Trial × Quantity.

Benchmarking is separated from dataset management and metric computation. There is no single score that validates the entire system. Evaluation is reported by task, joint, view, participant, acquisition track, recording condition, and supported domain as appropriate.

The reproducibility layer pins exact code, data snapshot, annotation, schema, split, model, preprocessing, calibration, configuration, environment, seed, and policy. Test partitions remain protected from model selection and training feedback. Independent validation is distinct from producer-side testing.

### 6.9 Performance intelligence and athlete-specific interpretation

The system progresses through distinct interpretation levels:

1. **Observation:** what is visible or measured?
2. **Kinematic interpretation:** what movement pattern is estimated?
3. **Biomechanical hypothesis:** what mechanisms might explain it, and what competing explanations remain?
4. **Technique assessment:** is there evidence of a task-relevant issue for this athlete and context?
5. **Coaching support:** what intervention could be considered, and how should its effect be evaluated?

An unusual movement is not automatically an error. The system must distinguish natural variation, measurement artefact, context-driven adaptation, technique change, and a potential technique issue.

Athlete profiles are versioned and may include anthropometry, range of motion, kinematic baseline, performance baseline, and individual variability. Comparisons prioritize the athlete's own context-matched history. Cross-athlete comparison requires compatible tasks, contexts, and measurement definitions.

Longitudinal analysis distinguishes transient change, persistent change, context-explained change, natural variability, and measurement-indeterminate outcomes. Performance improvement, adaptation, learning, retention, and transfer are separate claims.

### 6.10 Human feedback, active learning, and continual learning

Feedback sources remain distinct:

- Perceptual feedback about labels and visible events.
- Scientific feedback about measurement, inference, and validity.
- Coaching feedback about athlete-specific interpretation and intervention preferences.

Disagreements and adjudications are preserved. Coach preference is not evidence of intervention efficacy. Feedback must pass provenance, quality, adjudication, and learning-eligibility checks before it enters a training set.

Active learning selects frames, temporal windows, tracks, trials, or participant sessions according to calibrated uncertainty, model disagreement, out-of-distribution evidence, temporal inconsistency, scientific impact, and coverage gaps. Selection is budget-aware and includes protected random audits.

Continual learning must control forgetting, domain shift, and regression. Candidate updates are evaluated on frozen and appropriately disjoint benchmarks. Drift detection may trigger review; it does not authorize training, release, or deployment by itself.

### 6.11 Agent orchestration and research operations

Agents are constrained workflow workers, not unrestricted scientific authorities or free-form LLMs.

- Models estimate; agents execute bounded tasks and produce artifacts.
- An orchestrator resolves dependencies and schedules work.
- Independent validators check structural and cross-artifact consistency.
- A policy engine enforces permissions, risk, and autonomy limits.
- Human reviewers adjudicate scientific and coaching decisions.

The first implementation target is a modular monolith with clear Python interfaces, schema validation, persistent metadata, immutable artifact storage, durable task execution, structured logs, and reproducible workflow records. A service split is justified only by demonstrated scaling or isolation needs.

A workflow is a dependency graph. Failure in one branch should not invalidate unrelated outputs: invalid camera calibration may block a 3D estimate while allowing a valid 2D observation to remain available. On unsafe or unsupported conditions, the system must fail closed, abstain, or escalate.

## 7. Canonical evidence and artifact lifecycle

Every meaningful output should carry:

- Stable artifact ID and version.
- Artifact type and schema version.
- Source artifact IDs and exact versions.
- Producer model, agent, code commit, and configuration.
- Creation time and relevant native timestamps.
- Coordinate frame and units, where applicable.
- Epistemic status and uncertainty.
- Quality and eligibility assessments.
- Validity domain and limitations.
- Review, adjudication, and approval history.

The intended lineage is:

~~~text
Raw Stream
  -> Integrity and Quality Assessment
  -> Versioned Preprocessing
  -> Annotation / Perception Observations
  -> Tracking and Temporal Records
  -> Calibrated Quantities
  -> Physics / Biomechanics Estimates
  -> Reference and Scientific Validation
  -> Performance Interpretation
  -> Human Review and Decision
  -> Eligible Feedback / Learning Snapshot
~~~

This is a dependency model, not a mandatory single path. A module may produce a valid partial result when another dependency is unavailable.

## 8. Human scientific supervision and autonomy

The Human Scientific Supervisor defines acceptance criteria, reviews ambiguous or high-impact evidence, adjudicates scientific disagreements, approves dataset/reference releases, and authorizes model and policy changes. The interface should use risk-based review rather than requiring manual inspection of every frame, while retaining random audits of auto-accepted cases.

Autonomy is bounded by module, task, domain, and risk:

| Level | Allowed behaviour |
|---|---|
| L0 — Observe | Produce observations and reports only. |
| L1 — Assist | Suggest labels, analyses, experiments, or actions for human review. |
| L2 — Bounded execution | Execute pre-approved, low-risk, reversible tasks. |
| L3 — Conditional autonomy | Operate only in explicitly validated domains with monitoring, rollback, and escalation. |
| L4 — Broad autonomy | A distant research target requiring extensive independent validation and hard safety boundaries; not an assumed project capability. |

No level grants an agent authority to fabricate evidence, waive a quality gate, approve its own validation, change a protected test set, or deploy a model without the required human authorization.

## 9. Implementation status and claims boundary

This document describes the target research architecture. It does not assert that every module above exists in the repository.

At the main baseline used for this architecture update:

- The repository contains the bounded Serve Reel application and its supporting documentation.
- The Serve Reel implementation has narrower input, calibration, and analysis assumptions than the full research framework.
- The broader Field/Laboratory acquisition architecture, general multimodal fusion, full reference-data governance, complete physics/biomechanics engines, athlete-specific coaching, and autonomous research workflow remain architectural targets unless separately evidenced by merged code and validation.
- Pull requests and unmerged branches are not part of main; their work must not be described as released implementation.
- A passing unit test or schema-validation test establishes only the tested contract or code path. It does not establish end-to-end measurement accuracy, scientific validity, or generalization.

Implementation status should be maintained with explicit labels such as **implemented**, **tested**, **validated within scope**, **proposed**, **blocked**, and **optional**. These labels are not interchangeable.

## 10. Architectural decision rule

When choosing the next implementation step, prioritize:

1. A clear scientific question and target quantity.
2. Required data and a defensible reference strategy.
3. Provenance, calibration, and uncertainty requirements.
4. A minimal, independently testable capability.
5. A benchmark and acceptance criterion.
6. Human review and failure/abstention behaviour.
7. Reproducible implementation and only then broader automation.

The project should expand from reliable, evidence-grounded serve understanding toward biomechanical and performance intelligence—not from a large collection of unvalidated features toward an unsupported claim of a complete autonomous coach.


## 6.12 Workflow definition, orchestration, and execution control

Workflow execution is a first-class infrastructure capability. A workflow is a versioned, validated dependency graph, not an informal sequence of scripts.

Its logical components are:

- **Workflow Definition Registry:** immutable, versioned definitions with declared inputs, outputs, task contracts, dependency types, policies, and failure behaviour.
- **DAG Validator:** checks missing dependencies, cycles, contract compatibility, and required inputs before execution.
- **Dependency Resolver:** determines task readiness and distinguishes required success, required output, acceptable partial output, optional, conditional, quality-gate, and human-approval dependencies.
- **Execution Planner:** schedules ready tasks according to priority, dependency state, domain policy, and available resources.
- **Resource Manager:** accounts for CPU, GPU/VRAM, RAM, storage, I/O, worker capacity, and execution limits. Resource pressure must not silently change scientific settings or substitute an unvalidated model.
- **Execution Runtime:** runs bounded tasks, records attempts and checkpoints, and supports controlled pause, resume, cancellation, recovery, replay, and new runs.
- **Workflow State and Trace Store:** preserves state transitions, events, task attempts, artifacts, resource use, and causal lineage.

The initial implementation direction is a modular monolith with durable background execution, explicit task contracts, idempotent consumers, transactional event publication, and partial execution. Distributed services or a dedicated workflow platform should be introduced only when measured requirements justify them.

A workflow may complete partially. Failure of one branch must not erase valid independent results. For example, invalid camera calibration may block a 3D branch while valid 2D observations remain available. A completed workflow means execution finished; it does not mean scientific approval was granted.

## 6.13 Model registry, experiment governance, and controlled evolution

Model management is separate from model execution and deployment.

- **Model Definition** identifies a conceptual method or model family.
- **Model Version** identifies an immutable implementation and weight set.
- **Training Run** records a specific training execution.
- **Experiment** records the research question, hypothesis, controls, and analysis plan.
- **Evaluation Run** records an evaluation against exact dataset, split, benchmark, reference, and protocol versions.
- **Validation Record** states the evidence, scope, limitations, and independent-review status.
- **Release Record** captures an authorized decision for a declared use.
- **Deployment** identifies where and under which policy a model version is used.

Every model version must be traceable to code revision, artifact/weight hashes, training configuration, environment, training dataset snapshot, annotation and schema versions, and relevant run records. Names such as `best.pt` are not stable model identities.

The model lifecycle is scope-aware: Registered → Experimental → Candidate → Validated within scope → Approved → Canary → Production → Deprecated/Retired, with rejection and rollback paths. Validation is not universal: task, view, acquisition track, recording conditions, participant population, and intended use must be explicit.

Model comparisons must not collapse performance into one score. Pose evaluation includes per-joint, per-view, per-participant, and condition-specific results where relevant. Single-model baselines, best-single-model selection, per-joint adaptive selection, weighted fusion, and an oracle upper bound have different meanings; the oracle is diagnostic only and must never be treated as a deployable selector.

Training eligibility, benchmark eligibility, and reference eligibility are independent decisions. Test partitions remain protected. Continual learning must address forgetting, participant/domain leakage, correlated errors, and regression. Drift detection may trigger investigation, but does not authorize training, release, or deployment.

No model may approve its own validation, alter protected evaluation data, or deploy itself. Release and policy changes remain subject to the designated human approval process.

Detailed contract and governance rules: [Model Lifecycle and Experiment Governance](model_lifecycle.md).

## 6.14 Model serving and adaptive inference (architectural target)

Model serving and inference runtime are distinct from the Model Registry and Workflow Engine. The Registry establishes which exact model versions exist and their approved scopes; the serving layer loads and executes an authorized version; the inference runtime manages batching, device placement, resource limits, failures, and output provenance.

Adaptive routing may select a model or estimation strategy at Trial, temporal-window, frame, region, or joint level. Routing signals may include calibrated uncertainty, local image quality, visibility, occlusion, model disagreement, temporal consistency, domain validity, physical constraints, and measured historical error.

Permitted decisions include single-model selection, specialist routing, weighted fusion, temporal refinement, constraint-guided estimation, and abstention. Routing policy versions must be pinned to each run. A model's reported confidence is not directly comparable across models unless calibration supports that comparison. Correlated model errors must be considered before fusion.

The serving and routing design remains a target architecture until separately specified, implemented, tested, and validated. It must not be inferred from the existence of model weights or an inference script.

## 11. Cross-repository ownership and contract boundaries

The repositories have distinct responsibilities:

| Repository | Owns | Does not own |
|---|---|---|
| `TennisLabAI` | Research framework architecture, executable applications, orchestration, model/experiment lifecycle, inference, evaluation execution, and integration adapters | The authoritative annotation taxonomy and shared canonical schema definitions |
| `TennisLabAI-Annotation-Protocol` | Annotation semantics, CVAT mapping/templates, canonical research-record schemas, schema examples, and protocol-level contract tests | Model training, model serving, workflow scheduling, scientific release approval, or runtime orchestration |

TennisLabAI consumes a pinned Protocol schema/version and implements adapters against that exact contract. The Protocol remains framework-agnostic and must not encode TennisLabAI-specific runtime assumptions. Cross-repository changes require compatibility review and explicit version-pin updates.

A schema-valid record is structurally valid, not automatically a qualified reference, scientifically valid measurement, or approved dataset.



Implementation detail for execution governance is maintained in [Workflow Execution](workflow_execution.md); model and experiment governance is maintained in [Model Lifecycle](model_lifecycle.md). These documents inherit the same target-architecture status and must not be interpreted as evidence of implemented runtime capabilities.
