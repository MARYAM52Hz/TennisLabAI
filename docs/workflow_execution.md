# Workflow Execution and Autonomous Execution Control

**Status:** Proposed architecture; not an implementation claim.  
**Parent:** [System Architecture](architecture.md)

## 1. Purpose and authority boundary

The Workflow Engine executes versioned research and engineering workflows. It validates dependencies, schedules bounded tasks, manages resources and execution state, and records provenance. It does not decide scientific truth, qualify references, approve conclusions, release datasets, or authorize model deployment.

Operational autonomy is distinct from scientific decision authority.

## 2. Logical components

1. **Workflow Definition Registry** — immutable, versioned definitions with declared inputs, outputs, tasks, dependencies, policies, and failure semantics.
2. **DAG Validator** — checks cycles, missing tasks, unresolved dependencies, incompatible contracts, and unavailable required inputs before execution.
3. **Dependency Resolver** — determines task readiness and evaluates typed dependencies.
4. **Execution Planner** — schedules ready tasks under priority, policy, and resource constraints.
5. **Resource Manager** — accounts for CPU, GPU/VRAM, RAM, storage, I/O, worker slots, and execution budgets.
6. **Policy Controller** — enforces agent permissions, autonomy level, task/domain scope, risk, reversibility, and approval requirements.
7. **Execution Runtime** — dispatches tasks, tracks attempts, performs retries, and supports controlled pause/resume/cancel/recovery.
8. **State and Trace Store** — records state transitions, events, artifacts, resource usage, causal links, and audit history.

The initial deployment target is a modular monolith with durable background execution. A distributed workflow platform is not a prerequisite.

## 3. Workflow Definition

A definition must pin its schema version and declare:
- workflow ID and immutable version;
- input and output contracts;
- task IDs, agent/model capability requirements, and task configuration;
- dependency edges and their types;
- conditional branches and partial-output policy;
- resource requests and execution limits;
- quality gates and human-approval gates;
- retry, timeout, cancellation, and recovery behaviour;
- autonomy and permission policy.

Changing a released definition creates a new version. Existing Workflow Runs retain the exact definition they started with.

## 4. Dependency types

Supported logical dependency types should include:
- `required_success`;
- `required_output`;
- `partial_output_acceptable`;
- `optional_dependency`;
- `conditional_dependency`;
- `quality_gate_dependency`;
- `human_approval_dependency`.

A dependency is satisfied only under its declared semantics. A partial result must not silently satisfy a required-success edge.

## 5. Task readiness and partial execution

A task becomes ready only when:
1. required inputs exist and satisfy their contracts;
2. dependency conditions are satisfied;
3. policy permits execution;
4. required human approvals are present;
5. resources are available or reserved.

Independent branches may proceed when another branch fails or awaits review. For example, invalid camera calibration may block 3D reconstruction while allowing supported 2D analysis to continue.

Workflow completion is an execution state, not scientific approval.

## 6. Resource-aware scheduling

Tasks declare resource requests and limits. The Resource Manager schedules only within actual capacity. Resource pressure may defer or queue work, but must not silently change model versions, precision, preprocessing, or scientific settings. Any fallback must be explicitly approved, versioned, and reported.

## 7. Autonomy and policy

Autonomy is scoped by agent × task × domain × risk × reversibility × validation status × permission. A component may have permission to execute a validated low-risk preprocessing operation but no authority to alter human annotations or release a dataset.

Hard boundaries include:
- no mutation of immutable raw evidence;
- no silent overwrite of annotations or adjudications;
- no self-approval of validation;
- no unauthorized access to protected test data;
- no autonomous dataset/reference release;
- no autonomous model production deployment;
- no autonomous scientific-claim approval.

## 8. Human approval gates

Approval requests pin the exact artifact versions under review, scope, rationale, and requested decision. Decisions are append-only and may be superseded, not overwritten. A review gate should pause only dependent branches where possible.

## 9. State, retries, and recovery

Workflow, Task, and Attempt have separate state records. Support controlled pause, resume, cancel, replay, and new run creation. Replay resumes/reconstructs a recorded execution; a re-run creates a new run with new provenance.

Use at-least-once delivery with idempotent consumers. Retry transient infrastructure failures with bounded backoff; permanent contract/policy failures should fail closed. Incomplete outputs must not be published as complete artifacts. Checkpoints are task-specific and versioned.

## 10. Required records

At minimum:
- workflow_definition and workflow_version;
- workflow_run;
- task_definition and task_run;
- task_attempt;
- dependency_edge;
- resource_request and resource_allocation;
- policy_decision;
- human_approval_request and human_decision;
- execution_event and trace;
- checkpoint and recovery_record.

## 11. Acceptance criteria

- Invalid DAGs are rejected before execution.
- Duplicate event delivery does not duplicate side effects.
- Independent branches survive unrelated task failure.
- Partial outputs remain explicitly partial.
- Resource shortage queues or blocks work without silent scientific fallback.
- Policy-denied tasks cannot execute.
- Human approval is required for protected decisions.
- Pause/resume/replay/re-run preserve distinct semantics and provenance.
- Workflow completion never implies scientific approval.
- Every output can be traced to exact workflow, task, agent/model, code, input, and policy versions.
