# TennisLabAI Project Roadmap

**Roadmap type:** Research and engineering programme  
**Status:** Living plan; phases are dependency- and evidence-driven, not calendar promises  
**Architecture:** [System Architecture](architecture.md)

## 1. North-star objective

Develop TennisLabAI from a reliable tennis-serve video-understanding foundation into a scientifically defensible system for athlete-specific performance intelligence.

The programme has two connected outcomes:

- **Tennis Video Understanding:** robustly observe and represent player, pose, hands, racket, ball, court, phases, and events from real-world video.
- **Tennis Performance Intelligence:** use validated measurements and context to characterize movement, assess performance, form testable technique hypotheses, and support coach-led interventions.

The system must earn each capability through evidence. A roadmap item is not an implemented feature, a validated scientific claim, or a release commitment.

## 2. Scope and non-negotiable constraints

### Initial research scope

- Task: tennis serve.
- Views: side and back.
- Camera status: fixed and moving, preserved as acquisition metadata.
- Acquisition: separate Field and Controlled Laboratory tracks.
- Field input must remain practical with ordinary player-submitted RGB video. Multiple cameras, IMUs, or expensive equipment are not prerequisites.
- Laboratory sensing may add reference evidence when the instruments, calibration, synchronization, and data permissions are actually available.

### Constraints

- Preserve raw recordings and original annotations.
- Keep Field and Laboratory provenance separate.
- Keep observed, estimated, derived, model-implied, interpolated, predicted, and human-corrected quantities distinct.
- Use quantity-specific reference eligibility and uncertainty.
- Do not infer 3D biomechanics from 2D video without defensible calibration and validation.
- Do not treat IMU as universal ground truth; IMU is an optional modality.
- EMG, force plates, high-speed cameras, and instrumented rackets are optional future integrations, not assumed equipment.
- Do not equate unusual movement with a technique error.
- Do not claim injury diagnosis or prediction as a capability of the initial system.
- Human scientific supervision remains authoritative for adjudication, scientific approval, dataset release, and model deployment.

## 3. Current repository baseline

The following status refers to the repository's main branch at the baseline used for this roadmap update. It must be refreshed when this document is revised.

### Confirmed in main

- The repository includes the bounded Serve Reel application and its supporting documentation.
- Serve Reel is an executable video-and-annotation analysis path with specific supported assumptions and limitations.
- The broader research framework is not equivalent to the Serve Reel application.

### Not to be represented as merged implementation

- Work available only on an open pull request or another branch is not part of main.
- A draft PR, schema, design document, or passing isolated test does not establish an end-to-end released capability.
- The current Serve Reel path does not imply general support for all acquisition conditions, moving-camera calibration, multimodal fusion, or a complete athlete-performance intelligence system.

When status is updated, cite the relevant merged commit, test run, benchmark, and supported scope in the corresponding implementation documentation.

## 4. Programme phases

The phases below define a dependency-aware sequence. Some workstreams may proceed in parallel, but downstream scientific claims remain gated by their required inputs.

### Phase 0 — Establish the research framework and governance

**Objective:** Make the project direction, implementation boundary, and scientific decision process explicit.

Work:
- Maintain the system architecture and this roadmap as the canonical high-level design.
- Keep executable applications separate from research-framework modules.
- Maintain research questions, decision records, limitations, and implementation-status evidence.
- Establish stable schema/version references and review policies.
- Define the Human Scientific Supervisor role and approval boundaries.

Exit evidence:
- Architecture and roadmap are internally consistent.
- Current implementation and planned capabilities are clearly distinguished.
- Every major module has an owner, input/output contract, dependency, and validation strategy before implementation.

### Phase 1 — Canonical acquisition and trial data foundation

**Objective:** Represent field and laboratory recordings without losing source information.

Work:
- Define Participant, Session, Experiment, Trial, Stream, and acquisition provenance.
- Preserve raw files, hashes, original metadata, frame timing, variable-frame-rate information, and clock domains.
- Define consent, privacy, access, retention, and deletion policies.
- Support Field and Laboratory acquisition tracks with a shared canonical record model.
- Record camera status, view, quality, equipment, and missing/corrupted modalities.

Exit evidence:
- A trial can be traced to its original files and acquisition context.
- Missing and unavailable modalities remain explicit.
- Raw evidence is immutable and derived artifacts have traceable lineage.

### Phase 2 — Dataset engineering and lifecycle governance

**Objective:** Turn collections of recordings and annotations into versioned, scientifically usable datasets.

Work:
- Define dataset snapshots and immutable versions.
- Separate source records, annotation versions, adjudicated references, and derived data.
- Analyse composition, participant coverage, view, camera status, video quality, blur, occlusion, and acquisition track.
- Establish participant-disjoint, session-disjoint, and time-aware split policies as appropriate.
- Prevent leakage, near-duplicate contamination, and unauthorized test-set feedback.
- Add dataset eligibility, release, deprecation, access, and retention controls.

Exit evidence:
- Every experiment pins an exact dataset snapshot and split manifest.
- Dataset composition and limitations are reported.
- Test data cannot silently enter training or model selection.

### Phase 3 — Annotation quality, human review, and feedback governance

**Objective:** Establish trustworthy labels while reducing unnecessary manual effort.

Work:
- Integrate the companion TennisLabAI Annotation Protocol through pinned schema versions.
- Preserve court/lines, player, body keypoints, hands, racket, ball, phases, and events as distinct annotation targets.
- Use model-assisted proposals with human correction, review, and adjudication.
- Preserve original labels and every correction as versioned records.
- Define annotator agreement, expert adjudication, uncertainty, and reference-standard qualification.
- Introduce risk-based review, targeted expert review, and random audits.
- Classify perceptual, scientific, and coaching feedback separately.

Exit evidence:
- Annotation records have complete provenance and version history.
- Human verification is explicit rather than inferred from model confidence.
- Any benchmark reference set has a documented qualification scope and limitations.

### Phase 4 — Field-first video quality and preprocessing

**Objective:** Make variable-quality consumer video usable without inventing evidence.

Work:
- Implement video integrity and frame/timestamp quality assessment.
- Assess blur, exposure, compression, noise, camera motion, frame drops, and region-specific visibility.
- Build conservative, task-aware preprocessing branches for pose, ball, racket, court, and event tasks.
- Preserve coordinate transforms and temporal mappings through resize, crop, stabilization, or other operations.
- Compare processed outputs against original evidence and measure impact on downstream tasks.
- Route unsuitable inputs to alternative models, human review, or abstention.

Exit evidence:
- Processing is reproducible and never overwrites raw data.
- Each task has explicit quality and acceptance criteria.
- Enhancements are accepted only when their downstream benefit is demonstrated without unacceptable evidence distortion.

### Phase 5 — Reliable 2D tennis video understanding

**Objective:** Build independently measurable perception capabilities before making broad 3D claims.

Work:
- Player detection and tracking.
- Multi-model pose estimation with per-joint/per-view evaluation and calibrated selection or fusion.
- Hand and racket representation.
- Ball detection and temporal tracking.
- Court geometry and line/intersection understanding.
- Serve phases and event detection with timestamp uncertainty.
- Temporal continuity, visibility, occlusion, and failure handling.

Exit evidence:
- Each task has a benchmark and supported-domain statement.
- Performance is reported by joint, view, participant, and recording condition where relevant.
- The system can abstain and retain unresolved observations instead of fabricating complete tracks.

### Phase 6 — Calibration, metrology, and reference-data qualification

**Objective:** Establish when image observations support physical or biomechanical quantities.

Work:
- Define camera intrinsic/extrinsic calibration and the limits of planar homography.
- Define coordinate-frame conventions and versioned transforms.
- Establish quantity-specific reference definitions and eligibility.
- Record instrument calibration, uncertainty, temporal resolution, and known errors.
- Assess repeatability, reproducibility, drift, bias, and measurement error.
- Validate synchronization and coordinate compatibility before comparing modalities.

Exit evidence:
- Each reported physical quantity has a measurement definition, units, coordinate frame, validity domain, and uncertainty policy.
- Reference eligibility is assessed per trial and quantity.
- Unsupported 3D or biomechanical claims are blocked or clearly qualified.

### Phase 7 — Physics- and biomechanics-informed estimation

**Objective:** Add scientific constraints without replacing or overstating visual evidence.

Work:
- Develop court-geometry and ball-dynamics estimation where reference and video quality permit.
- Develop racket-impact and human-biomechanics estimation with explicit observability limits.
- Maintain a Quantity Registry and dependency graph.
- Assess identifiability and competing hypotheses.
- Introduce OpenSim through a validated adapter only when required kinematics, scaling, coordinate conventions, and external-force inputs are defensible.
- Separate kinematic estimates from inverse-dynamics and muscle-force claims.

Exit evidence:
- Each engine is independently evaluated for a declared quantity and domain.
- Estimated and model-implied quantities remain distinguishable.
- Physics/biomechanics constraints improve validated performance or consistency without concealing model error.

### Phase 8 — Multimodal laboratory integration

**Objective:** Test whether additional laboratory modalities provide measurable value beyond video.

Work:
- Add optional IMU ingestion with placement, calibration, clock, and synchronization records.
- Evaluate late fusion first, then task-specific intermediate or early fusion experiments.
- Preserve modality-specific uncertainty and disagreement.
- Test missing modalities, synchronization perturbations, and calibration errors.
- Add other modalities only when access, calibration, governance, and scientific value are established.

Exit evidence:
- Each added modality demonstrates incremental value for a defined quantity or task.
- Fusion is not treated as ground truth and does not hide correlated errors.
- Field-video operation remains available without laboratory equipment.

### Phase 9 — Athlete-specific performance intelligence

**Objective:** Move from movement description to validated, context-aware performance interpretation.

Work:
- Build versioned athlete profiles and context-matched personal baselines.
- Define performance metrics with explicit quantities, aggregation, uncertainty, and applicability.
- Compare serves within athlete before cross-athlete comparisons.
- Distinguish natural variability, context effects, measurement error, and persistent change.
- Assess technique hypotheses with evidence, alternatives, and expert disagreement.
- Track performance, adaptation, learning, retention, and transfer as separate outcomes.

Exit evidence:
- Baselines are supported by sufficient eligible data and measurement quality.
- Longitudinal changes exceed relevant measurement/natural-variability thresholds or are reported as indeterminate.
- Technique assessments are traceable to observations and validated quantities.

### Phase 10 — Coaching support and learning evaluation

**Objective:** Support coaches and athletes with testable, personalized, and reviewable interventions.

Work:
- Separate coach preferences from evidence of intervention efficacy.
- Propose low-risk, context-specific training hypotheses for human review.
- Record intervention exposure, adherence, outcome, retention, and transfer.
- Evaluate coach/athlete feedback with provenance and adjudication.
- Use active learning to select informative samples under a review budget.
- Train from eligible, versioned feedback snapshots and protect against forgetting and regression.

Exit evidence:
- Recommendations state their evidence and limitations.
- Human approval is required for intervention decisions.
- Claimed learning is supported by longitudinal retention/transfer evidence, not immediate performance change alone.

### Phase 11 — Constrained agents and research automation

**Objective:** Automate bounded workflows after the underlying scientific contracts are stable.

Work:
- Introduce schema-driven agents for acquisition, quality, perception, estimation, validation, reporting, and review routing.
- Use dependency-aware orchestration and immutable artifact outputs.
- Add policy enforcement, least privilege, audit logs, idempotency, and failure recovery.
- Automate only pre-approved low-risk tasks first.
- Allow research-plan adaptation only within explicitly approved bounds.
- Keep scientific approval, dataset release, and model deployment under human control.

Exit evidence:
- Agents operate only within declared contracts and permissions.
- Independent validators and human escalation paths are effective.
- Autonomy is granted per module, task, domain, and risk only after independent validation.

## 5. Cross-cutting validation programme

Every phase must contribute to a common evaluation ecosystem:

- **Perception:** detection, keypoint, localization, visibility, and tracking metrics.
- **Temporal:** phase classification, event timing, continuity, and timestamp uncertainty.
- **Geometry and 3D:** calibration error, reprojection, coordinate consistency, and 3D reference comparison.
- **Physics and biomechanics:** quantity-specific error, uncertainty, identifiability, and reference eligibility.
- **Performance intelligence:** baseline stability, context sensitivity, change detection, and expert review.
- **Learning and coaching:** intervention outcome, retention, transfer, and disagreement.
- **Robustness:** field/lab, side/back, fixed/moving camera, lighting, blur, occlusion, resolution, compression, and unseen participants.
- **Scientific integrity:** provenance, split integrity, reproducibility, independent validation, and negative-result retention.
- **Human-AI collaboration:** review burden, correction rate, critical error escape, audit quality, and adjudication traceability.

No single aggregate score can substitute for these separate claims.

## 6. Dependency gates

The following gates prevent premature downstream claims:

| Gate | Required evidence before proceeding |
|---|---|
| Dataset-ready | Provenance, consent/access, integrity, snapshot, annotation version, and split integrity |
| Annotation-reference-ready | Defined scope, qualified annotators/review, agreement and adjudication, uncertainty, and limitations |
| 2D-task-ready | Task-specific benchmark, supported-domain evidence, and failure/abstention policy |
| Calibration-ready | Calibration provenance, transform validity, coordinate conventions, and uncertainty |
| Multimodal-ready | Valid stream identity, clock mapping, synchronization, calibration, and modality-specific quality |
| Biomechanics-ready | Eligible quantities, appropriate references, measurement model, identifiability, and required external inputs |
| Performance-ready | Validated metrics, applicable personal baseline, context control, and longitudinal uncertainty |
| Learning-ready | Adjudicated feedback, learning eligibility, protected test data, and regression evaluation |
| Autonomy-ready | Independent validation, monitoring, rollback, bounded permissions, and human escalation |

A failed gate blocks only the dependent claim or branch where possible; it should not erase valid partial evidence.

## 7. Prioritization policy

Choose work by:

1. Scientific importance and relevance to the north-star objectives.
2. Dependency criticality and whether it unlocks later work.
3. Expected information gain and reduction of important uncertainty.
4. Data and reference availability.
5. Feasibility, cost, and operational risk.
6. Ability to define a meaningful benchmark and acceptance criterion.

Expected information gain is not a substitute for scientific importance. High-impact foundational work may be prioritized even when it does not immediately produce a user-facing feature.

## 8. Release and maturity policy

Use explicit maturity states:

- **Proposed:** design only.
- **Experimental:** implementation exists but is exploratory.
- **Candidate:** passes defined internal checks and is ready for broader evaluation.
- **Validated within scope:** independent evidence supports the declared domain and limitations.
- **Approved:** required human governance is complete.
- **Production:** released with monitoring, rollback, and maintenance.
- **Deprecated/Retired:** no longer recommended or supported.

A model, dataset, benchmark, or module has its own lifecycle. A release in one module does not validate the whole platform.

## 9. Immediate next engineering priorities

The next work should follow repository evidence and open-PR review rather than assume that all conceptual phases are ready to implement:

1. Keep the high-level architecture, roadmap, and implementation-status documentation aligned.
2. Complete the current canonical-record and loss-aware annotation integration through its own review path; keep its unmerged status explicit until merged.
3. Reconcile the companion Annotation Protocol schemas, examples, and version pins with the consuming repository.
4. Audit the current Serve Reel implementation boundary against the intended Field/Laboratory data model.
5. Select one narrow, end-to-end field-video capability with a defensible reference and benchmark.
6. Expand only after that capability passes its declared quality, validation, and reproducibility gates.

## 10. Roadmap maintenance

For every roadmap update, record:

- Date and base commit.
- Phase and work item.
- Status and evidence links.
- Tests and benchmark runs, including their exact code/data/schema versions.
- Supported scope and known limitations.
- Blocking dependencies and next acceptance criterion.

Do not mark a phase complete because documentation was written, a schema was added, or isolated unit tests passed. Completion requires the phase's stated exit evidence.


## 11. Cross-cutting engineering foundations

The following capabilities support multiple research phases. They are architectural workstreams, not claims that a production runtime already exists.

### 11.1 Workflow execution foundation

Define versioned workflow contracts, DAG validation, dependency resolution, task readiness, resource-aware scheduling, partial execution, durable state, idempotency, checkpoint/recovery, and audit traces. Human approval gates must pause only the affected dependency branches where possible.

### 11.2 Model and experiment lifecycle

Establish Model Definition/Version, immutable model artifacts, Experiment, Training Run, Evaluation Run, Validation Record, Release Record, and Deployment as separate entities. Pin exact code, weights, dataset snapshot, split, annotation, schema, preprocessing, configuration, environment, and policy versions.

### 11.3 Inference and adaptive routing

Specify model serving separately from model registration and workflow scheduling. Route by validated task/domain scope and calibrated evidence; support specialist models, per-joint selection, fusion, and abstention. Detailed runtime design follows the workflow and model-lifecycle contracts.

### 11.4 Human authority and autonomy boundaries

Operational autonomy (scheduling and executing pre-approved tasks) is distinct from scientific authority (qualifying references, approving conclusions, releasing datasets, or deploying models). Agents may propose and execute within bounded permissions; they cannot waive scientific gates or approve their own outputs.

## 12. Repository alignment snapshot

This snapshot records the repository state inspected on 2026-12-26 and must be refreshed when the branches change.

- TennisLabAI `main` contains the research-framework architecture and roadmap merged in commit `ccc6c525843bdabe3fe5caa825775b9b1226fc9d`.
- TennisLabAI PR #2 remains an open Draft concerning canonical-record/CVAT integration and associated research assessment and experiment/evaluation code. Its contents are not part of `main` until merged.
- TennisLabAI-Annotation-Protocol PR #1 remains an open Draft containing the canonical research-record and expanded research/evaluation contracts. Its contents are not part of that repository's `main` until merged.
- The two draft PRs must be reviewed together for exact schema pins, compatibility, and implementation-status claims. Do not duplicate their contracts in a new parallel schema.
- The current Serve Reel application remains a bounded executable path; its supported assumptions must not be generalized to the entire research framework.

## 13. Revised implementation sequence

1. Reconcile and review the open cross-repository canonical-record PRs, including schema compatibility and implementation claims.
2. Establish the Protocol repository as the authoritative owner of annotation and canonical-record contracts, with exact version pins in TennisLabAI.
3. Audit the merged Serve Reel implementation against the target research architecture and retain its bounded scope.
4. Implement the smallest persistent artifact/run and provenance foundation needed by the first end-to-end research workflow.
5. Implement a minimal Workflow Engine slice: definition/version, DAG validation, task state, dependency resolution, durable execution, and traceability.
6. Establish the Model Registry and reproducible Experiment/Training/Evaluation records before expanding model training.
7. Implement one independently testable perception capability and its benchmark before broad model serving or adaptive routing.
8. Add inference serving and adaptive routing only after model contracts, validation scope, and runtime resource requirements are established.
9. Expand to calibration, multimodal, biomechanics, and athlete-specific intelligence only when their evidence gates are met.

No phase is complete because a design document or schema exists. Each exit decision requires implementation evidence, tests, validation results, supported scope, and known limitations.
