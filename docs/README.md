# Documentation

This directory is the research and engineering record for TennisLabAI. It documents the target research framework, current executable applications, scientific decisions, protocols, experiments, and project evolution.

## Start here

- [System Architecture](architecture.md) — canonical target architecture, module boundaries, scientific principles, evidence lifecycle, and implementation claims boundary.
- [Project Roadmap](roadmap.md) — dependency-aware research and engineering phases, exit evidence, validation gates, and immediate priorities.

## Research documentation

- [Research Questions](research_questions.md) — research objectives and hypotheses.
- [Literature Review](literature_review.md) — related work and evidence summaries.
- [Experimental Protocol](experimental_protocol.md) — experimental design and procedures.
- [Decision Log](decision_log.md) — versioned design and research decisions.
- [Dataset Documentation](dataset.md) — dataset definitions, structure, and governance.
- [Glossary](glossary.md) — technical terminology.
- [References](references.md) — bibliography and external resources.

## Executable application documentation

- [Serve Reel documentation](serve_reel/) — pipeline, data formats, input and label standards, calibration, reliability, decisions, extension recipes, and restore guidance.

## Documentation policy

The architecture and roadmap describe intended system capabilities; they do not assert that those capabilities are implemented. The repository's merged code, tests, validation reports, and release records determine implementation status. Open pull requests and unmerged branches must be identified as pending work.

The documentation evolves with the project. Update the architecture when system boundaries or scientific contracts change, and update the roadmap only when status is supported by traceable implementation or validation evidence.


## Architecture and execution governance

- [Workflow Execution](workflow_execution.md) — versioned DAGs, dependency resolution, resource-aware scheduling, autonomy policy, human gates, and recovery.
- [Model Lifecycle](model_lifecycle.md) — model registry, experiment governance, validation scope, release, deployment, monitoring, and rollback.
