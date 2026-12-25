🎾 TennisLabAI

A Multimodal AI Framework for Markerless Tennis Biomechanics

Bridging Computer Vision, Wearable IMUs, Musculoskeletal Simulation, and Artificial Intelligence for Explainable Sports Biomechanics.

Overview

TennisLabAI is an open scientific research framework for multimodal human motion analysis in tennis.

The project integrates:

Markerless Motion Capture
Wearable IMU Sensors
Musculoskeletal Simulation (OpenSim)
Machine Learning
Sensor Fusion
Explainable AI

to build a reproducible pipeline for biomechanics research beyond traditional motion capture laboratories.

Unlike conventional biomechanics workflows that rely exclusively on laboratory equipment, TennisLabAI investigates how low-cost RGB cameras can be combined with wearable sensors to achieve reliable biomechanical measurements in real-world environments.

Research Vision

The long-term vision of TennisLabAI is to establish an open scientific ecosystem for multimodal sports biomechanics.

The framework aims to bridge laboratory-grade sensing with modern computer vision, enabling accurate, reproducible, and explainable movement analysis for:

Researchers
Sports Scientists
Coaches
Clinicians
Athletes

Although tennis serves as the primary case study, the framework is designed to generalize to other sports and human movement analysis applications.

Research Questions

This project investigates several key scientific questions.

Can markerless computer vision estimate biomechanical variables with accuracy comparable to laboratory-grade IMU systems?
How can multimodal sensor fusion improve robustness and reliability?
Which biomechanical variables are most informative for performance assessment and injury prevention?
Can musculoskeletal simulation improve the interpretability of computer vision measurements?
How can explainable AI support personalized coaching?
Research Ecosystem

TennisLabAI is part of a larger research ecosystem.

                     TennisLabAI Ecosystem

                 ┌────────────────────────────┐
                 │      TennisLabAI           │
                 │  AI + Biomechanics Engine  │
                 └──────────────┬─────────────┘
                                │
                                │ consumes
                                ▼
      ┌────────────────────────────────────────────┐
      │ TennisLabAI Annotation Protocol            │
      │ Human-in-the-Loop Gold Standard Annotation │
      └────────────────────────────────────────────┘
                                │
                                │ generates
                                ▼
              Gold Standard Biomechanics Dataset
Pipeline
Athlete

│

├── RGB Camera

├── Wearable IMU

│

▼

Synchronization

▼

Pose Estimation

▼

Sensor Fusion

▼

OpenSim

▼

Machine Learning

▼

Performance Assessment

▼

Injury Risk Prediction
Repository Structure
src/
├── pose_estimation/
├── imu/
├── opensim/
├── fusion/
├── ml/
├── evaluation/
└── visualization/
Related Repository
TennisLabAI Annotation Protocol

The annotation methodology used in this project is documented separately.

It defines:

Annotation Taxonomy
CVAT Skeleton Specification
Human-in-the-Loop Workflow
IMU Validation
Gold Standard Dataset Schema

The resulting annotations are consumed by TennisLabAI for training, evaluation, and biomechanical analysis.

Current Status

Current development focuses on:

Repository architecture
Experimental design
Annotation framework integration
Dataset protocol development
Sensor synchronization
OpenSim integration

Implementation is being added incrementally.

Long-Term Goal

Develop an open scientific platform for multimodal biomechanics that supports reproducible research and can be extended beyond tennis to general human movement analysis.


Serve Reel Module (serve_reel/)

A working, tested one-command pipeline that turns a single phone video of a tennis serve plus CVAT labels into an analysis reel (3D reconstruction, joint-angle scorecard against the literature, posture charts, serve-type check) with an explicit reliability grade (A-D) for every reported number.

Highlights

Two camera setups: behind the baseline (scale from court points) and at the side (scale from player height)
Single-camera 3D lift with constant bone lengths, ballistic ball fit (gravity as an independent scale check)
Optional posture charts (--charts) and a reliability/QC system (qc.json, qc.md)
Specification of video standards, label properties, scale calibration with and without labels, and handling of human labelling error

Start here: serve_reel/README.md. Standards and calibration: docs/serve_reel/INPUT_STANDARDS_AND_CALIBRATION.md. Pipeline, data formats, decisions, extension recipes: docs/serve_reel/. Canonical record integration status: docs/serve_reel/CANONICAL_INTEGRATION.md.


## Research quality and validation

The current research-assessment artifact builders and their validation boundaries are documented in [docs/serve_reel/RESEARCH_QUALITY_VALIDATION.md](docs/serve_reel/RESEARCH_QUALITY_VALIDATION.md). They provide structured, reproducible assessment artifacts; they do not yet implement automated image QC or validate scientific metrics.


## Research experiment management

The research experiment layer records versioned experiment protocols, immutable dataset snapshots, split manifests, execution runs and trials. Cross-artifact validation is implemented in [research_experiments.py](serve_reel/code/common/research_experiments.py) and documented in [RESEARCH_EXPERIMENT_MANAGEMENT.md](docs/serve_reel/RESEARCH_EXPERIMENT_MANAGEMENT.md). Schema contracts and examples are maintained in the companion [TennisLabAI Annotation Protocol](https://github.com/MARYAM52Hz/TennisLabAI-Annotation-Protocol/tree/work/canonical-research-record/schema).


## Baseline and Metric Registry

The EM-02 cross-artifact validator for versioned Baselines, Metrics and Trial-specific Metric Results is documented in [docs/serve_reel/RESEARCH_METRICS.md](docs/serve_reel/RESEARCH_METRICS.md). It validates provenance and scientific preconditions; it does not calculate metrics or grant scientific approval.


## Scientific comparison and pairing

The EM-02D comparison layer validates Metric Result ↔ Metric Observation Set provenance and deterministically pairs sample-level observations across Baselines. It preserves unmatched and failed observations and emits paired differences only where both values are valid. See [RESEARCH_COMPARISON.md](docs/serve_reel/RESEARCH_COMPARISON.md). Statistical inference, Parquet loading/checksum verification and scientific approval remain separate stages.


## Statistical comparison

The EM-02D-03 statistical layer provides participant-cluster bootstrap confidence intervals, participant-cluster sign-flip permutation tests, paired standardized effect sizes, and Holm / Benjamini-Hochberg adjustment. Its supported result contract is checked against the pinned Protocol Comparison schema in CI. See [RESEARCH_STATISTICS.md](docs/serve_reel/RESEARCH_STATISTICS.md). Other declared statistical methods fail closed until implemented and tested.


### Research Comparison Reports

The reproducible report builder is implemented in `serve_reel/code/common/research_comparison_report.py`. It transforms a computed Comparison and its pinned Metric definition into a versioned report, preserves stratified rows and sample accounting, and explicitly separates directional interpretation, statistical evidence, practical significance and scientific approval.


## Scientific Benchmark Validation

The cross-artifact validator in [RESEARCH_BENCHMARK_VALIDATION.md](./docs/serve_reel/RESEARCH_BENCHMARK_VALIDATION.md) checks reference scope, coordinate compatibility, split/leakage integrity, baseline applicability, Metric Result provenance and sample accounting. It builds a versioned validation record against the Protocol schema; it does not rank models or approve scientific superiority.


## Pose benchmark design

The proposed [Pose Benchmark Design](./docs/serve_reel/POSE_BENCHMARK_DESIGN.md) specifies leakage-safe model-level versus joint-level evaluation, validation-only selector tuning, reference requirements, participant-cluster inference and recording-condition robustness. It is a protocol proposal, not evidence of an executed or validated experiment.


## Human reference qualification

For human 2D reference data, benchmark validation now requires a linked, versioned Reference Standard Qualification artifact. The exact reference ID/version, source Dataset Snapshot, keypoint schema and qualified scope must match. Missing qualification evidence leaves the benchmark pending; an explicitly unqualified or mismatched reference blocks interpretation. `qualified_with_limitations` remains visible as a benchmark limitation. This gate does not independently prove annotation quality; it verifies the declared qualification record and its linkage.
