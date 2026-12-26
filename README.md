# TennisLabAI

**Evidence-grounded research framework for tennis video understanding and athlete-specific performance intelligence.**

TennisLabAI develops from a bounded tennis-serve video-analysis application toward a modular, scientifically defensible research framework. The initial research scope is the tennis serve, with side and back views and both fixed and moving camera conditions represented in the data model.

The long-term objectives are:

- **Tennis Video Understanding:** represent players, body pose, hands, racket, ball, court geometry, serve phases, and events from video.
- **Tennis Performance Intelligence:** interpret validated observations in biomechanical and athlete-specific context, develop testable technique hypotheses, and support coach-led decisions.

These are research objectives, not claims that every capability is implemented or validated.

## Start here

- [System Architecture](docs/architecture.md) — target architecture, module boundaries, scientific principles, workflow execution, model lifecycle, and repository responsibilities.
- [Project Roadmap](docs/roadmap.md) — dependency-aware research and engineering sequence with exit evidence.
- [Documentation index](docs/README.md) — research, governance, and application documentation.
- [Serve Reel](serve_reel/README.md) — bounded executable application and its actual input, calibration, and output limitations.

## Acquisition principles

TennisLabAI preserves two acquisition tracks:

- **Field:** ordinary player-submitted RGB video. Expensive cameras, multiple views, IMUs, and laboratory instruments are not prerequisites.
- **Controlled Laboratory:** team-recorded video and optional reference streams when instruments, calibration, synchronization, permissions, and uncertainty are documented.

Both tracks use shared versioned data contracts while retaining separate provenance and validity domains. IMU, EMG, force plates, high-speed cameras, and instrumented rackets are not assumed to be available.

## Repository ecosystem

The companion [TennisLabAI Annotation Protocol](https://github.com/MARYAM52Hz/TennisLabAI-Annotation-Protocol) owns annotation semantics, CVAT mappings, and versioned canonical research-record contracts. This repository consumes pinned Protocol versions and implements application, workflow, model, and analysis capabilities.

## Scientific and engineering principles

- Preserve raw recordings and original annotations; derived data is versioned.
- Distinguish observations, estimates, derived/model-implied values, interpolation, predictions, and human corrections.
- Treat uncertainty, calibration, provenance, and task-specific eligibility as first-class.
- Evaluate models by task and supported domain; for pose, report joint/view/condition performance rather than one aggregate score.
- Preserve disagreement and allow abstention when evidence is insufficient.
- Protect test data and require reproducible, independently reviewable evaluation.
- Keep operational agent autonomy separate from scientific approval and release authority.
- Do not equate unusual movement with a technique error or make unsupported clinical claims.

## Current implementation boundary

The merged repository contains the bounded **Serve Reel** application and supporting research documentation. Its executable assumptions and limitations are documented in [the Serve Reel guide](serve_reel/README.md).

The broader research architecture—including general field-video understanding, complete workflow orchestration, model registry and lifecycle, adaptive model serving, multimodal fusion, full biomechanics, and athlete-specific coaching—is developed incrementally. A design, schema, draft pull request, or passing isolated test does not establish an end-to-end validated capability.

Implementation status must be supported by merged code, relevant tests, exact data/schema/model versions, benchmark evidence, and a declared supported scope. Open pull requests and unmerged branches are pending work, not released features.

## Development

The project prioritizes small, reproducible capabilities with explicit contracts, independent validation, failure/abstention behaviour, and human scientific oversight. See the [roadmap](docs/roadmap.md) before treating an architectural target as an implementation task.
